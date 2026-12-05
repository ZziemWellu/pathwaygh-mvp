"""Typed-number templates for the Nigeria JSS Basic Science draft lessons
(issue #116): weight, mass and gravity, for the gravitation lesson. New
numbers on every attempt; every answer is computed here.

The multiple choice questions for these lessons are hand-written, in
scripts/ng_jss_science_questions.py. Written by AI (Claude): drafts until a
Nigerian teacher checks them.
"""

from __future__ import annotations

from fractions import Fraction

from modules.assignments.templates.base import Pool, fmt

G_EARTH = 10  # N/kg, as JSS textbooks round it
G_MOON = Fraction(16, 10)  # N/kg

THINGS = [("a bag of rice", 25, 50), ("a pupil", 30, 60), ("a basket of tomatoes", 8, 30), ("a tuber of yam", 2, 9),
          ("a carton of noodles", 5, 12), ("a jerrycan of water", 10, 25), ("a goat", 15, 40)]


def gr_weight(p: Pool):
    thing, lo, hi = p.rng.choice(THINGS)
    mass = p.rng.randint(lo, hi)
    p.numeric(f"Taking g = {G_EARTH} N/kg, what is the weight on earth of {thing} with a mass of {mass} kg?",
              mass * G_EARTH,
              f"Weight = mass × g = {mass} × {G_EARTH} = {mass * G_EARTH} N.",
              "easy", unit="N")


def gr_mass(p: Pool):
    thing, lo, hi = p.rng.choice(THINGS)
    mass = p.rng.randint(lo, hi)
    weight = mass * G_EARTH
    p.numeric(f"{thing[0].upper() + thing[1:]} weighs {weight} N on earth. Taking g = {G_EARTH} N/kg, what is its mass?",
              mass,
              f"Mass = weight ÷ g = {weight} ÷ {G_EARTH} = {mass} kg.",
              "medium", unit="kg")


def gr_moon_weight(p: Pool):
    mass = p.rng.choice([5, 10, 15, 20, 25, 30, 40, 45, 50, 60, 75])
    weight = mass * G_MOON
    p.numeric(f"On the moon, g is about {fmt(G_MOON)} N/kg. What would an astronaut's tool bag of mass {mass} kg weigh there?",
              weight,
              f"Weight = mass × g = {mass} × {fmt(G_MOON)} = {fmt(weight)} N. (On earth the same bag weighs {mass} × {G_EARTH} = {mass * G_EARTH} N; its mass, {mass} kg, is the same in both places.)",
              "hard", unit="N")


LESSONS = [
    ("ng-jss-science-gravitation", "gravity", "Gravitation, weight and the earth in space", [gr_weight, gr_mass, gr_moon_weight]),
]


def pool_prefix(prefix: str) -> str:
    """Template ids start with this; the stored pool's ids use the same prefix."""
    return f"ng-jss-sci-{prefix}"
