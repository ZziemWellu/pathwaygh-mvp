// Learning Hotspot - Progressive Web App Service Worker
// Changing these names clears older caches when this worker activates. v3 and
// before stored signed-in API responses; v4 kept the removed Explore pages'
// public data. Moving on from both matters.
const CACHE_NAME = 'learning-hotspot-v5';
const STATIC_CACHE = 'learning-hotspot-static-v5';
const DYNAMIC_CACHE = 'learning-hotspot-dynamic-v5';

// No API response is kept for offline use: any of them may hold a child's
// details, phones are often shared, and a cache lookup by address can't tell
// whose data it holds. (The one exception, Explore's public career and
// university data, went with Explore.)

// Assets to cache on install
const STATIC_ASSETS = [
  '/',
  '/index.html',
  '/manifest.json',
  '/offline.html',
  '/icons/icon-72x72.png',
  '/icons/icon-96x96.png',
  '/icons/icon-128x128.png',
  '/icons/icon-144x144.png',
  '/icons/icon-152x152.png',
  '/icons/icon-192x192.png',
  '/icons/icon-384x384.png',
  '/icons/icon-512x512.png'
];

// Install event - cache static assets
self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(STATIC_CACHE)
      .then(cache => {
        console.log('Caching static assets');
        return cache.addAll(STATIC_ASSETS);
      })
      .then(() => self.skipWaiting())
  );
});

// Activate event - clean old caches
self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys().then(cacheNames => {
      return Promise.all(
        cacheNames.map(cacheName => {
          if (cacheName !== STATIC_CACHE && 
              cacheName !== DYNAMIC_CACHE &&
              cacheName !== CACHE_NAME) {
            console.log('Deleting old cache:', cacheName);
            return caches.delete(cacheName);
          }
        })
      );
    }).then(() => self.clients.claim())
  );
});

// Fetch event - serve from cache or network
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  
  // Skip non-GET requests
  if (event.request.method !== 'GET') {
    return event.respondWith(fetch(event.request));
  }
  
  // Check if it's an API request
  if (url.pathname.startsWith('/api/')) {
    return event.respondWith(handleAPIRequest(event.request));
  }
  
  // Check if it's a static asset
  if (isStaticAsset(url)) {
    return event.respondWith(handleStaticRequest(event.request));
  }
  
  // Default: network first with cache fallback
  return event.respondWith(
    fetch(event.request)
      .then(response => {
        // Cache successful responses
        if (response.status === 200) {
          const responseClone = response.clone();
          caches.open(DYNAMIC_CACHE).then(cache => {
            cache.put(event.request, responseClone);
          });
        }
        return response;
      })
      .catch(() => {
        return caches.match(event.request)
          .then(cachedResponse => {
            if (cachedResponse) {
              return cachedResponse;
            }
            // Return offline page if available
            return caches.match('/offline.html');
          });
      })
  );
});

// Handle API requests
async function handleAPIRequest(request) {
  try {
    // A completed round trip - even a 4xx/5xx from the server - is not an
    // "offline" condition and must reach the caller unchanged, so real
    // errors (401 session expiry, 403 permission, 404, validation 400s)
    // aren't misreported as connectivity loss. Only an actual fetch()
    // failure below means offline.
    return await fetch(request);
  } catch (error) {
    // Return offline API response
    return new Response(JSON.stringify({
      error: 'offline',
      message: 'You are offline. Please reconnect to access API.'
    }), {
      headers: { 'Content-Type': 'application/json' },
      status: 503
    });
  }
}

// Handle static requests
async function handleStaticRequest(request) {
  const cached = await caches.match(request);
  if (cached) {
    return cached;
  }
  
  try {
    const response = await fetch(request);
    if (response.status === 200) {
      const responseClone = response.clone();
      caches.open(STATIC_CACHE).then(cache => {
        cache.put(request, responseClone);
      });
      return response;
    }
    return response;
  } catch (error) {
    return new Response('Resource not available offline', { status: 404 });
  }
}

// Helper: Check if URL is a static asset
function isStaticAsset(url) {
  const extensions = ['.js', '.css', '.png', '.jpg', '.jpeg', '.gif', '.svg', '.ico', '.webp'];
  return extensions.some(ext => url.pathname.endsWith(ext));
}

// Push notification handling
self.addEventListener('push', event => {
  const data = event.data ? event.data.json() : {};
  
  const options = {
    body: data.body || 'New update from Learning Hotspot',
    icon: '/icons/icon-192x192.png',
    badge: '/icons/badge-72x72.png',
    vibrate: [200, 100, 200],
    data: {
      url: data.url || '/'
    },
    actions: [
      { action: 'open', title: 'Open' },
      { action: 'dismiss', title: 'Dismiss' }
    ]
  };
  
  event.waitUntil(
    self.registration.showNotification(
      data.title || 'Learning Hotspot Update',
      options
    )
  );
});

// Notification click handler
self.addEventListener('notificationclick', event => {
  event.notification.close();
  
  if (event.action === 'dismiss') {
    return;
  }
  
  const url = event.notification.data?.url || '/';
  event.waitUntil(
    clients.openWindow(url)
  );
});

console.log('✅ Learning Hotspot Service Worker loaded');
