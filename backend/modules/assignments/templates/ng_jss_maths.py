"""Question makers for the Nigeria JSS Mathematics reading lessons
(data/courses/drafts/ng_jss_mathematics.md, issue #116).

The same pattern as jhs_maths.py: a maker that writes a typed-number question
is a template, so every assignment attempt gets new numbers from it; the
multiple choice makers feed the stored pools in
data/assignments/ng/ng-jss-mathematics/, which
scripts/build_assignments_ng_jss_maths.py writes from a fixed seed.

Every answer is computed here, never typed by hand. Written by AI (Claude):
all of it is a draft until a Nigerian teacher has checked it.
"""

from __future__ import annotations

from collections import Counter
from fractions import Fraction
from math import gcd

from modules.assignments.templates.base import Pool, fmt, join

COURSE = "ng-jss-mathematics"

NAMES = ["Chidi", "Ngozi", "Tunde", "Aisha", "Emeka", "Funke", "Musa", "Zainab", "Ifeanyi", "Bola",
         "Usman", "Amaka", "Segun", "Hauwa", "Obinna", "Kemi", "Ibrahim", "Chiamaka", "Yusuf", "Adaeze"]
CITIES = ["Lagos", "Kano", "Enugu", "Ibadan", "Abuja", "Port Harcourt", "Kaduna", "Jos", "Benin City", "Owerri"]


def pool_prefix(prefix: str) -> str:
    """Question ids in the pool files, and template ids, start with this."""
    return f"ng-jss-math-{prefix}"


def naira(x) -> str:
    """₦12,500 or ₦1,250.50."""
    value = float(x)
    if value.is_integer():
        return f"₦{int(value):,}"
    return f"₦{value:,.2f}"


def commas(n: int) -> str:
    return f"{n:,}"


def _name(p: Pool) -> str:
    return p.rng.choice(NAMES)


# ---------------------------------------------------------------------------
# Lesson 1: Whole numbers and place value (JSS 1)
# ---------------------------------------------------------------------------

PLACES = [(1, "units"), (10, "tens"), (100, "hundreds"), (1_000, "thousands"), (10_000, "ten thousands"),
          (100_000, "hundred thousands"), (1_000_000, "millions"), (10_000_000, "ten millions"),
          (100_000_000, "hundred millions"), (1_000_000_000, "billions")]


def _number_with_distinct_digits(rng, digits: int) -> int:
    first = rng.randint(1, 9)
    rest = rng.sample([d for d in range(10) if d != first], digits - 1)
    return int(str(first) + "".join(map(str, rest)))


def wn_digit_value(p: Pool):
    n = _number_with_distinct_digits(p.rng, p.rng.randint(7, 9))
    text = str(n)
    k = p.rng.randint(0, len(text) - 2)
    digit = int(text[k])
    if digit == 0:
        raise ValueError("pick another digit")
    place = 10 ** (len(text) - 1 - k)
    value = digit * place
    name = dict(PLACES)[place]
    p.numeric(f"What is the value of the digit {digit} in {commas(n)}?",
              value,
              f"Count the places from the right: units, tens, hundreds, thousands, and so on. The {digit} is in the {name} place, so its value is {digit} × {commas(place)} = {commas(value)}.",
              "easy")


def wn_place_name(p: Pool):
    n = _number_with_distinct_digits(p.rng, p.rng.randint(7, 10))
    text = str(n)
    k = p.rng.randint(0, len(text) - 4)
    digit = text[k]
    place = 10 ** (len(text) - 1 - k)
    correct = dict(PLACES)[place]
    others = [name for value, name in PLACES if value in (place * 10, place // 10, place * 100, place // 100) and name != correct]
    p.mcq(f"In the number {commas(n)}, which place is the digit {digit} in?",
          correct, others,
          f"Read the places from the right: units, tens, hundreds, thousands, ten thousands, hundred thousands, millions, ten millions, hundred millions, billions. The {digit} is in the {correct} place.",
          "easy")


def _words_below_thousand(n: int) -> str:
    ones = ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
            "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
    tens = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
    parts = []
    if n >= 100:
        parts.append(f"{ones[n // 100]} hundred")
        n %= 100
        if n:
            parts.append("and")
    if n >= 20:
        parts.append(tens[n // 10] + (f"-{ones[n % 10]}" if n % 10 else ""))
    elif n:
        parts.append(ones[n])
    return " ".join(parts)


def in_words(n: int) -> str:
    """British English, the way Nigerian schools write it: 'two million, four hundred and five thousand and twelve'."""
    groups = [(1_000_000_000, "billion"), (1_000_000, "million"), (1_000, "thousand")]
    parts = []
    for size, word in groups:
        if n >= size:
            parts.append(f"{_words_below_thousand(n // size)} {word}")
            n %= size
    text = ", ".join(parts)
    if n:
        last = _words_below_thousand(n)
        text = f"{text} and {last}" if text and n < 100 else (f"{text}, {last}" if text else last)
    return text


def wn_words_to_figures(p: Pool):
    millions = p.rng.randint(2, 95)
    thousands = p.rng.choice([p.rng.randint(1, 9) * 100 + p.rng.randint(0, 9), p.rng.randint(11, 99)])
    units = p.rng.randint(1, 99)
    n = millions * 1_000_000 + thousands * 1_000 + units
    wrong_gap = millions * 1_000_000 + thousands * 100 + units  # thousands written in the wrong place
    wrong_zero = int(f"{millions}{thousands}{units}")  # no zeros kept
    wrong_more = n * 10
    p.mcq(f"Write in figures: {in_words(n)}.",
          commas(n), [commas(wrong_gap), commas(wrong_zero), commas(wrong_more)],
          f"Fill each group of three places: {millions} million, then {thousands:03d} thousand, then {units:03d} units. "
          f"So the number is {commas(n)}. Each group after the millions must have exactly three digits, so keep the zeros.",
          "medium")


def wn_compare(p: Pool):
    base = p.rng.randint(10, 99) * 1_000_000 + p.rng.randint(100, 999) * 1_000
    nums = list(dict.fromkeys([base + p.rng.randint(0, 999) for _ in range(4)]))
    if len(nums) < 4:
        raise ValueError("repeat")
    biggest = max(nums)
    city = p.rng.choice(CITIES)
    p.mcq(f"Four traders in {city} made these sales in a year, in naira. Which is the largest amount?",
          naira(biggest), [naira(x) for x in nums if x != biggest],
          "All four have the same millions and thousands, so compare the last three digits (the hundreds, tens and units). "
          f"The largest is {naira(biggest)}.",
          "easy")


def wn_population_sum(p: Pool):
    a, b = p.rng.sample(CITIES, 2)
    x = p.rng.randint(100_000, 900_000)
    y = p.rng.randint(100_000, 900_000)
    p.numeric(f"A survey counted {commas(x)} children of school age in one part of {a} and {commas(y)} in one part of {b}. How many children is that altogether?",
              x + y,
              f"Add, keeping the digits in their places: {commas(x)} + {commas(y)} = {commas(x + y)}.",
              "easy")


def wn_difference(p: Pool):
    name = _name(p)
    price = p.rng.randint(15, 60) * 100_000
    paid = p.rng.randint(2, price // 100_000 - 5) * 100_000 + p.rng.choice([0, 25_000, 50_000, 75_000])
    left = price - paid
    p.numeric(f"{name}'s father is buying a used car for {naira(price)}. He has paid {naira(paid)}. How many naira does he still owe?",
              left,
              f"Subtract what he has paid from the price: {naira(price)} − {naira(paid)} = {naira(left)}.",
              "medium", unit="naira")


def wn_millions_count(p: Pool):
    zeros = p.rng.choice([(6, "one million"), (9, "one billion"), (12, "one trillion")])
    correct = str(zeros[0])
    p.mcq(f"How many zeros are there in {zeros[1]} written in figures?",
          correct, [str(zeros[0] - 3), str(zeros[0] + 3), str(zeros[0] - 1)],
          "One thousand is 1,000 (3 zeros), one million is 1,000,000 (6 zeros), one billion is 1,000,000,000 (9 zeros) and one trillion has 12 zeros. "
          f"So {zeros[1]} has {correct} zeros.",
          "easy")


# ---------------------------------------------------------------------------
# Lesson 2: Fractions, decimals and percentages (JSS 1)
# ---------------------------------------------------------------------------

def _frac(f: Fraction) -> str:
    return f"{f.numerator}/{f.denominator}"


def fr_percent_of(p: Pool):
    pct = p.rng.choice([5, 10, 15, 20, 25, 30, 40, 50, 75])
    amount = p.rng.randint(4, 60) * 100
    ans = Fraction(amount * pct, 100)
    name = _name(p)
    p.numeric(f"{name} saved {pct}% of {naira(amount)}. How many naira did {name} save?",
              ans,
              f"{pct}% means {pct} out of 100. {pct}/100 × {commas(amount)} = {fmt(ans)}. {name} saved {naira(ans)}.",
              "easy", unit="naira")


def fr_to_percent(p: Pool):
    den = p.rng.choice([2, 4, 5, 10, 20, 25, 50])
    num = p.rng.randint(1, den - 1)
    f = Fraction(num, den)
    if f.denominator != den:
        raise ValueError("not in lowest terms")
    pct = f * 100
    p.numeric(f"Write {num}/{den} as a percentage. (Type the number only.)",
              pct,
              f"Multiply by 100: {num}/{den} × 100 = {fmt(pct)}%.",
              "easy", unit="%")


def fr_to_decimal(p: Pool):
    den = p.rng.choice([4, 5, 8, 20, 25])
    num = p.rng.randint(1, den - 1)
    f = Fraction(num, den)
    if f.denominator != den:
        raise ValueError("not in lowest terms")
    p.numeric(f"Write {num}/{den} as a decimal.",
              f,
              f"Divide the numerator by the denominator: {num} ÷ {den} = {fmt_exact(f)}.",
              "medium", tolerance=0.0001)


def fr_equivalent(p: Pool):
    a, b = p.rng.choice([(1, 2), (2, 3), (3, 4), (2, 5), (3, 5), (4, 7), (5, 6), (3, 8)])
    k = p.rng.randint(2, 6)
    correct = f"{a * k}/{b * k}"
    wrong = [f"{a + k}/{b + k}", f"{a * k}/{b + k}", f"{a + 1}/{b * k}"]
    wrong = [w for w in wrong if Fraction(*map(int, w.split("/"))) != Fraction(a, b)]
    p.mcq(f"Which fraction is equivalent to {a}/{b}?",
          correct, wrong,
          f"Multiply the numerator and the denominator by the same number. {a} × {k} = {a * k} and {b} × {k} = {b * k}, so {a}/{b} = {correct}. "
          "Adding the same number to the top and bottom does not give an equivalent fraction.",
          "easy")


def fr_order(p: Pool):
    fracs = list(dict.fromkeys(p.rng.sample([Fraction(1, 2), Fraction(2, 3), Fraction(3, 4), Fraction(3, 5), Fraction(5, 8),
                                             Fraction(1, 3), Fraction(2, 5), Fraction(4, 5), Fraction(5, 6)], 3)))
    asc = sorted(fracs)
    correct = ", ".join(_frac(f) for f in asc)
    wrong = [", ".join(_frac(f) for f in reversed(asc)),
             ", ".join(_frac(f) for f in sorted(fracs, key=lambda f: f.denominator)),
             ", ".join(_frac(f) for f in sorted(fracs, key=lambda f: f.numerator)),
             ", ".join(_frac(f) for f in [asc[1], asc[0], asc[2]])]
    lcm = asc[0].denominator
    for f in asc[1:]:
        lcm = lcm * f.denominator // gcd(lcm, f.denominator)
    p.mcq(f"Arrange in ascending order (smallest first): {', '.join(_frac(f) for f in fracs)}",
          correct, [w for w in wrong if w != correct],
          f"Change each fraction to the same denominator, {lcm}: "
          + ", ".join(f"{_frac(f)} = {f.numerator * lcm // f.denominator}/{lcm}" for f in fracs)
          + f". Now compare the numerators: {correct}.",
          "medium")


def fr_simplest(p: Pool):
    a, b = p.rng.choice([(2, 3), (3, 4), (3, 5), (4, 5), (5, 6), (2, 7), (5, 8), (7, 9)])
    k = p.rng.randint(3, 9)
    correct = f"{a}/{b}"
    # Divided by only part of the common factor: equal in value, but not in lowest terms.
    d = next((f for f in (2, 3) if k % f == 0 and f < k), None)
    half_way = f"{a * k // d}/{b * k // d}" if d else f"{a}/{b * k}"
    p.mcq(f"Reduce {a * k}/{b * k} to its lowest terms.",
          correct, [half_way, f"{b}/{a}", f"{a * k - 1}/{b * k - 1}"],
          f"Divide the top and bottom by their highest common factor, {k}: {a * k} ÷ {k} = {a}, {b * k} ÷ {k} = {b}. "
          f"So {a * k}/{b * k} = {correct}.",
          "easy")


def fr_percent_to_fraction(p: Pool):
    pct = p.rng.choice([10, 20, 25, 40, 50, 60, 75, 80])
    f = Fraction(pct, 100)
    correct = _frac(f)
    p.mcq(f"Write {pct}% as a fraction in its lowest terms.",
          correct, [f"{pct}/10", f"1/{pct}", _frac(Fraction(100 - pct, 100)) if pct != 50 else "1/4", f"{pct}/1000"],
          f"{pct}% = {pct}/100. Divide the top and bottom by {gcd(pct, 100)}: {correct}.",
          "easy")


# ---------------------------------------------------------------------------
# Lesson 3: Profit, loss, simple interest and discount (JSS 2)
# ---------------------------------------------------------------------------

def tr_profit_percent(p: Pool):
    cost = p.rng.choice([800, 1_200, 1_500, 2_000, 2_400, 4_000, 5_000, 8_000, 12_000])
    pct = p.rng.choice([10, 15, 20, 25, 30, 40, 50])
    profit = Fraction(cost * pct, 100)
    if profit.denominator != 1:
        raise ValueError("not whole naira")
    sell = cost + profit
    item = p.rng.choice(["a wristwatch", "a carton of noodles", "a pair of sandals", "a school bag", "a crate of eggs"])
    p.numeric(f"A trader at a market in {p.rng.choice(CITIES)} bought {item} for {naira(cost)} and sold it for {naira(sell)}. What is the percentage profit?",
              pct,
              f"Profit = selling price − cost price = {naira(sell)} − {naira(cost)} = {naira(profit)}. "
              f"Percentage profit = profit ÷ cost price × 100 = {fmt(profit)} ÷ {commas(cost)} × 100 = {pct}%.",
              "medium", unit="%")


def tr_loss(p: Pool):
    cost = p.rng.randint(20, 90) * 500
    loss = p.rng.randint(1, 15) * 250
    sell = cost - loss
    name = _name(p)
    p.numeric(f"{name} bought a phone for {naira(cost)} and later sold it for {naira(sell)}. How much did {name} lose, in naira?",
              loss,
              f"Loss = cost price − selling price = {naira(cost)} − {naira(sell)} = {naira(loss)}.",
              "easy", unit="naira")


def tr_simple_interest(p: Pool):
    principal = p.rng.choice([5_000, 10_000, 20_000, 25_000, 40_000, 50_000, 80_000, 100_000])
    rate = p.rng.choice([2, 4, 5, 6, 8, 10, 12])
    time = p.rng.randint(2, 5)
    interest = Fraction(principal * rate * time, 100)
    name = _name(p)
    p.numeric(f"{name}'s mother saves {naira(principal)} in a cooperative that pays {rate}% simple interest per annum. What interest does she earn in {time} years?",
              interest,
              f"I = P × R × T ÷ 100 = {commas(principal)} × {rate} × {time} ÷ 100 = {naira(interest)}.",
              "medium", unit="naira")


def tr_discount(p: Pool):
    price = p.rng.randint(6, 60) * 500
    pct = p.rng.choice([5, 10, 15, 20, 25])
    discount = Fraction(price * pct, 100)
    pay = price - discount
    item = p.rng.choice(["a school uniform", "a mathematical set", "a pair of school shoes", "a dictionary"])
    p.numeric(f"A shop in {p.rng.choice(CITIES)} marks {item} at {naira(price)} and gives a {pct}% discount. How much does a customer pay?",
              pay,
              f"Discount = {pct}% of {naira(price)} = {pct}/100 × {commas(price)} = {naira(discount)}. "
              f"Amount paid = {naira(price)} − {naira(discount)} = {naira(pay)}.",
              "medium", unit="naira")


def tr_commission(p: Pool):
    sales = p.rng.randint(4, 40) * 10_000
    pct = p.rng.choice([2, 3, 5, 10])
    comm = Fraction(sales * pct, 100)
    name = _name(p)
    p.numeric(f"{name} sells recharge cards and is paid a commission of {pct}% on sales. In one week the sales were {naira(sales)}. What is the commission?",
              comm,
              f"Commission = {pct}% of {naira(sales)} = {pct}/100 × {commas(sales)} = {naira(comm)}.",
              "easy", unit="naira")


def tr_concepts(p: Pool):
    p.mcq("A trader sells an item for less than she paid for it. What does she make?",
          "A loss", ["A profit", "A discount", "Simple interest"],
          "When the selling price is less than the cost price, the difference is a loss. Loss = cost price − selling price.",
          "easy")
    p.mcq("Percentage profit is calculated as...",
          "profit ÷ cost price × 100", ["profit ÷ selling price × 100", "cost price ÷ profit × 100", "selling price − cost price × 100"],
          "Percentage profit (and loss) is always worked out on the cost price: profit ÷ cost price × 100.",
          "easy")
    p.mcq("In the simple interest formula I = PRT/100, what does R stand for?",
          "The rate per cent per year", ["The amount repaid", "The number of years", "The principal"],
          "P is the principal (the amount saved or borrowed), R is the rate per cent per annum and T is the time in years.",
          "easy")
    p.mcq("A discount is...",
          "an amount taken off the marked price", ["the profit a trader makes", "money added to a bill as a fee", "interest paid by a bank"],
          "A discount is a reduction on the marked price. A 10% discount on ₦5,000 takes ₦500 off, so the customer pays ₦4,500.",
          "easy")


def tr_selling_price(p: Pool):
    cost = p.rng.choice([1_000, 2_000, 2_500, 4_000, 5_000, 6_000, 10_000])
    pct = p.rng.choice([10, 20, 25, 30, 40])
    profit = cost * pct // 100
    p.mcq(f"A tailor in {p.rng.choice(CITIES)} spends {naira(cost)} making a dress and wants a {pct}% profit. What should she sell it for?",
          naira(cost + profit), [naira(profit), naira(cost - profit), naira(cost + pct)],
          f"Profit = {pct}% of {naira(cost)} = {naira(profit)}. Selling price = cost price + profit = {naira(cost)} + {naira(profit)} = {naira(cost + profit)}.",
          "medium")


def tr_bill(p: Pool):
    units = p.rng.randint(60, 250)
    rate = p.rng.choice([50, 65, 70, 80, 90])
    fixed = p.rng.choice([500, 750, 1_000, 1_200])
    total = units * rate + fixed
    wrong1 = units * rate
    wrong2 = (units + fixed) * rate if (units + fixed) * rate != total else total + rate
    wrong3 = units * (rate + fixed)
    p.mcq(f"An electricity bill charges {naira(rate)} for each unit used plus a fixed charge of {naira(fixed)}. A family in {p.rng.choice(CITIES)} used {units} units. What is the bill?",
          naira(total), [naira(wrong1), naira(wrong2), naira(wrong3)],
          f"Cost of the units = {units} × {naira(rate)} = {naira(units * rate)}. Add the fixed charge: {naira(units * rate)} + {naira(fixed)} = {naira(total)}.",
          "medium")


# ---------------------------------------------------------------------------
# Lesson 4: Approximation (JSS 2)
# ---------------------------------------------------------------------------

def _round_half_up(x: Fraction, places: int) -> Fraction:
    """Round as taught in school: 5 and above rounds up."""
    scale = Fraction(10) ** places
    scaled = x * scale
    whole = scaled.numerator // scaled.denominator
    if scaled - whole >= Fraction(1, 2):
        whole += 1
    return Fraction(whole) / scale


def ap_nearest(p: Pool):
    n = p.rng.randint(10_000, 999_999)
    unit, word = p.rng.choice([(10, "ten"), (100, "hundred"), (1_000, "thousand")])
    ans = int(_round_half_up(Fraction(n, unit), 0)) * unit
    p.numeric(f"Round {commas(n)} to the nearest {word}.",
              ans,
              f"Look at the digit to the right of the {word}s place. If it is 5 or more, round up; if it is less than 5, round down. "
              f"{commas(n)} to the nearest {word} is {commas(ans)}.",
              "easy")


def ap_decimal_places(p: Pool):
    x = Fraction(p.rng.randint(1_000, 99_999), 1_000)
    if (x * 1_000) % 10 == 0:
        raise ValueError("needs a third decimal place")
    places = p.rng.choice([1, 2])
    ans = _round_half_up(x, places)
    digit = int((x * 10 ** (places + 1)) % 10)
    p.numeric(f"Write {fmt_exact(x)} correct to {places} decimal place{'s' if places > 1 else ''}.",
              ans,
              f"Look at decimal place {places + 1}: it is {digit}. "
              + ("That is 5 or more, so round up." if digit >= 5 else "That is less than 5, so leave the digit before it as it is.")
              + f" {fmt_exact(x)} ≈ {fmt_exact(ans, places)}.",
              "medium", tolerance=0)


def fmt_exact(x: Fraction, places: int | None = None) -> str:
    """A decimal written in full (base.fmt stops at 2 places)."""
    if places is None:
        places = 0
        while (x * 10 ** places).denominator != 1:
            places += 1
    return f"{float(x):.{places}f}"


def ap_sig_figs(p: Pool):
    n = p.rng.randint(1_000, 99_999)
    sf = p.rng.choice([1, 2, 3])
    digits = len(str(n))
    unit = 10 ** (digits - sf)
    ans = int(_round_half_up(Fraction(n, unit), 0)) * unit
    p.numeric(f"Write {commas(n)} correct to {sf} significant figure{'s' if sf > 1 else ''}.",
              ans,
              f"Count {sf} figure{'s' if sf > 1 else ''} from the first non-zero digit on the left, then round, filling the places after them with zeros so the size of the number stays the same. "
              f"{commas(n)} ≈ {commas(ans)} ({sf} s.f.).",
              "medium")


def ap_sig_fig_count(p: Pool):
    case = p.rng.choice([
        ("0.0045", "2", ["4", "5", "3"], "The zeros before the 4 only show the place value, so they are not significant. The significant figures are 4 and 5: two."),
        ("3.07", "3", ["2", "1", "4"], "A zero between two non-zero digits is significant. 3, 0 and 7 are all significant: three."),
        ("0.250", "3", ["2", "4", "1"], "The leading zero is not significant. The final zero after the decimal point is significant, because it was written on purpose: 2, 5 and 0, so three."),
        ("40.6", "3", ["2", "1", "4"], "The zero between 4 and 6 is significant: 4, 0 and 6, so three."),
        ("0.108", "3", ["4", "2", "1"], "The zero before the decimal point is not significant; the zero between 1 and 8 is. That gives 1, 0 and 8: three."),
    ])
    number, correct, wrong, why = case
    p.mcq(f"How many significant figures are there in {number}?",
          correct, wrong, why, "medium")


def ap_estimate(p: Pool):
    a = p.rng.randint(21, 89) * 10 + p.rng.randint(1, 4)
    b = p.rng.randint(11, 49)
    if b % 10 == 5:
        raise ValueError("ambiguous rounding")
    ra = int(_round_half_up(Fraction(a, 100), 0)) * 100
    rb = int(_round_half_up(Fraction(b, 10), 0)) * 10
    est = ra * rb
    exact = a * b
    p.mcq(f"Estimate {a} × {b} by first rounding {a} to the nearest hundred and {b} to the nearest ten.",
          commas(est), [commas(exact), commas(ra * b), commas(a * rb) if a * rb != est else commas(est + 1000)],
          f"{a} ≈ {ra} and {b} ≈ {rb}. So the estimate is {ra} × {rb} = {commas(est)}. (The exact answer is {commas(exact)}, which is close.)",
          "medium")


def ap_round_money(p: Pool):
    kobo = p.rng.randint(1, 99)
    while kobo == 50:
        kobo = p.rng.randint(1, 99)
    whole = p.rng.randint(100, 9_999)
    amount = Fraction(whole * 100 + kobo, 100)
    ans = _round_half_up(amount, 0)
    other = whole if ans > whole else whole + 1
    wrong = [naira(other), naira(_round_half_up(amount, -1)), naira(whole + 100)]
    p.mcq(f"Round {naira(amount)} to the nearest naira.",
          naira(ans), wrong,
          f"There are 100 kobo in a naira. {kobo} kobo is {'50 kobo or more, so round up' if kobo >= 50 else 'less than 50 kobo, so round down'}: {naira(ans)}.",
          "easy")


# ---------------------------------------------------------------------------
# Lesson 5: Simplifying algebraic expressions (JSS 1)
# ---------------------------------------------------------------------------

def _term(c: int, v: str) -> str:
    if c == 1:
        return v
    if c == -1:
        return f"−{v}"
    return f"{fmt(c)}{v}"


def _expr(cx: int, x: str, cy: int, y: str) -> str:
    first = _term(cx, x)
    if cy == 0:
        return first
    sign = "+" if cy > 0 else "−"
    return f"{first} {sign} {_term(abs(cy), y)}"


def al_collect(p: Pool):
    x, y = p.rng.sample(["a", "b", "m", "n", "x", "y"], 2)
    a, b, c, d = p.rng.randint(2, 9), p.rng.randint(1, 9), p.rng.randint(1, 9), p.rng.randint(1, 9)
    cx, cy = a + c, b - d
    if cy == 0:
        raise ValueError("y-terms cancel")
    correct = _expr(cx, x, cy, y)
    wrong = [_expr(cx, x, b + d, y), f"{fmt(cx + cy)}{x}{y}", _expr(a - c if a != c else a + c + 1, x, cy, y), _expr(cx, x, -cy, y)]
    p.mcq(f"Simplify: {_term(a, x)} + {_term(b, y)} + {_term(c, x)} − {_term(d, y)}",
          correct, wrong,
          f"Collect like terms: {_term(a, x)} + {_term(c, x)} = {_term(cx, x)}, and {_term(b, y)} − {_term(d, y)} = {_term(cy, y)}. "
          f"{x} and {y} are unlike terms, so they stay apart: {correct}.",
          "medium")


def al_coefficient(p: Pool):
    v = p.rng.choice(["x", "y", "p", "k"])
    a, b, c = p.rng.randint(4, 15), p.rng.randint(1, 9), p.rng.randint(1, 9)
    s = a - b + c
    p.numeric(f"Simplify {_term(a, v)} − {_term(b, v)} + {_term(c, v)}. What number is in front of {v} in your answer?",
              s,
              f"All three are like terms. Work with the numbers: {a} − {b} + {c} = {s}, so the answer is {_term(s, v)} and the number in front of {v} (the coefficient) is {s}.",
              "easy")


def al_expand(p: Pool):
    v = p.rng.choice(["x", "a", "t"])
    k, a, b = p.rng.randint(2, 7), p.rng.randint(2, 6), p.rng.randint(1, 9)
    correct = f"{k * a}{v} + {k * b}"
    p.mcq(f"Expand: {k}({a}{v} + {b})",
          correct, [f"{k * a}{v} + {b}", f"{a}{v} + {k * b}", f"{k + a}{v} + {k + b}", f"{k * a + k * b}{v}"],
          f"Multiply every term inside the bracket by {k}: {k} × {a}{v} = {k * a}{v} and {k} × {b} = {k * b}. So {k}({a}{v} + {b}) = {correct}.",
          "medium")


def al_expand_simplify(p: Pool):
    v = p.rng.choice(["x", "y", "m"])
    k, a, b, c = p.rng.randint(2, 5), p.rng.randint(1, 5), p.rng.randint(1, 6), p.rng.randint(1, 9)
    coef = k * a + c
    const = k * b
    p.numeric(f"Expand and simplify {k}({_term(a, v)} + {b}) + {_term(c, v)}. What is the coefficient of {v}?",
              coef,
              f"{k}({_term(a, v)} + {b}) = {_term(k * a, v)} + {const}. Add {_term(c, v)}: {_term(k * a, v)} + {_term(c, v)} = {_term(coef, v)}. "
              f"The expression is {_term(coef, v)} + {const}, so the coefficient of {v} is {coef}.",
              "hard")


def al_substitute(p: Pool):
    a, b = p.rng.randint(2, 9), p.rng.randint(1, 12)
    x, y = p.rng.randint(1, 8), p.rng.randint(1, 6)
    value = a * x - b * y
    p.numeric(f"Find the value of {a}x − {_term(b, 'y')} when x = {x} and y = {y}.",
              value,
              f"Replace each letter with its value: {a} × {x} − {b} × {y} = {a * x} − {b * y} = {fmt(value)}.",
              "medium")


def al_word(p: Pool):
    n, ruler = p.rng.randint(2, 6), p.rng.randint(2, 9) * 50
    name = _name(p)
    correct = f"{n}x + {ruler}"
    p.mcq(f"A biro costs x naira. {name} buys {n} biros and one ruler that costs ₦{ruler}. Which expression gives the total cost in naira?",
          correct, [f"{n}(x + {ruler})", f"{n + ruler}x", f"x + {n * ruler}"],
          f"{n} biros cost {n} × x = {n}x naira. The ruler is bought once, so its price is added once: {correct}. "
          f"{n}(x + {ruler}) would mean {n} rulers.",
          "medium")


def al_like_terms(p: Pool):
    a, b = p.rng.sample(["x", "y", "p", "q"], 2)
    c1, c2 = p.rng.randint(2, 9), p.rng.randint(2, 9)
    correct = f"{c1}{a}{b} and {c2}{b}{a}"
    p.mcq("Which pair are like terms?",
          correct, [f"{c1}{a} and {c2}{a}²", f"{c1}{a} and {c2}{b}", f"{c1}{a}²{b} and {c2}{a}{b}²"],
          f"Like terms have the same letters with the same powers. {a}{b} and {b}{a} are the same, because {a} × {b} = {b} × {a}. So {correct} are like terms.",
          "medium")


# ---------------------------------------------------------------------------
# Lesson 6: Simple equations (JSS 1)
# ---------------------------------------------------------------------------

def eq_one_step(p: Pool):
    x = p.rng.randint(2, 30)
    b = p.rng.randint(3, 40)
    op = p.rng.choice(["+", "−"])
    c = x + b if op == "+" else x - b
    p.numeric(f"Solve: x {op} {b} = {fmt(c)}",
              x,
              (f"Subtract {b} from both sides: x = {fmt(c)} − {b} = {x}." if op == "+" else f"Add {b} to both sides: x = {fmt(c)} + {b} = {x}.")
              + f" Check: {x} {op} {b} = {fmt(c)}.",
              "easy")


def eq_two_step(p: Pool):
    x = p.rng.randint(-5, 15)
    a = p.rng.randint(2, 9)
    b = p.rng.randint(1, 20)
    c = a * x + b
    p.numeric(f"Solve: {a}x + {b} = {fmt(c)}",
              x,
              f"Subtract {b} from both sides: {a}x = {fmt(c)} − {b} = {fmt(a * x)}. Divide both sides by {a}: x = {fmt(a * x)} ÷ {a} = {fmt(x)}. "
              f"Check: {a} × {fmt(x)} + {b} = {fmt(c)}.",
              "medium")


def eq_both_sides(p: Pool):
    x = p.rng.randint(1, 12)
    a, c = p.rng.sample(range(2, 10), 2)
    if a < c:
        a, c = c, a
    b = p.rng.randint(1, 15)
    d = a * x + b - c * x
    p.numeric(f"Solve: {a}x + {b} = {c}x + {d}",
              x,
              f"Take {c}x from both sides: {a - c}x + {b} = {d}. Take {b} from both sides: {a - c}x = {d - b}. Divide by {a - c}: x = {x}.",
              "hard")


def eq_word(p: Pool):
    name = _name(p)
    price = p.rng.randint(3, 25) * 50
    n = p.rng.randint(2, 6)
    extra = p.rng.randint(2, 12) * 100
    total = n * price + extra
    item = p.rng.choice(["exercise books", "loaves of bread", "bottles of water", "packets of biscuits"])
    p.numeric(f"{name} bought {n} {item} and paid {naira(extra)} for transport. Altogether {name} spent {naira(total)}. Form an equation and find the price of one, in naira.",
              price,
              f"Let the price of one be x naira. Then {n}x + {extra} = {total}. Subtract {extra}: {n}x = {total - extra}. Divide by {n}: x = {price}. One costs {naira(price)}.",
              "medium", unit="naira")


def eq_first_step(p: Pool):
    a, b = p.rng.randint(2, 9), p.rng.randint(2, 20)
    c = a * p.rng.randint(1, 10) + b
    p.mcq(f"To solve {a}x + {b} = {c}, what is the best first step?",
          f"Subtract {b} from both sides", [f"Divide only the left side by {a}", f"Add {b} to both sides", f"Subtract {a} from both sides"],
          f"Undo the + {b} first by subtracting {b} from both sides: {a}x = {c - b}. Then divide both sides by {a}. "
          "Whatever you do to one side you must do to the other.",
          "easy")


def eq_check(p: Pool):
    x = p.rng.randint(2, 9)
    a, b = p.rng.randint(2, 6), p.rng.randint(1, 15)
    c = a * x - b
    p.mcq(f"Which value of x makes {a}x − {b} = {c} true?",
          f"x = {x}", [f"x = {x + 1}", f"x = {x - 1}", f"x = {c + b}"],
          f"Try x = {x}: {a} × {x} − {b} = {a * x} − {b} = {c}. That matches the right-hand side, so x = {x}.",
          "easy")


def eq_divide(p: Pool):
    x = p.rng.randint(2, 12) * p.rng.choice([2, 3, 4, 5])
    k = p.rng.choice([2, 3, 4, 5])
    if x % k:
        raise ValueError("not whole")
    b = p.rng.randint(1, 10)
    c = x // k + b
    p.numeric(f"Solve: x/{k} + {b} = {c}",
              x,
              f"Subtract {b} from both sides: x/{k} = {c - b}. Multiply both sides by {k}: x = {c - b} × {k} = {x}.",
              "medium")


# ---------------------------------------------------------------------------
# Lesson 7: Perimeter and area of plane shapes (JSS 1)
# ---------------------------------------------------------------------------

def pa_rect_perimeter(p: Pool):
    l, w = p.rng.randint(5, 40), p.rng.randint(3, 25)
    if l == w:
        raise ValueError("square")
    p.numeric(f"A rectangular classroom floor is {l} m long and {w} m wide. What is its perimeter?",
              2 * (l + w),
              f"Perimeter of a rectangle = 2 × (length + width) = 2 × ({l} + {w}) = 2 × {l + w} = {2 * (l + w)} m.",
              "easy", unit="m")


def pa_rect_area(p: Pool):
    l, w = p.rng.randint(4, 30), p.rng.randint(3, 20)
    p.numeric(f"A school farm is a rectangle {l} m long and {w} m wide. What is its area?",
              l * w,
              f"Area of a rectangle = length × width = {l} × {w} = {l * w} m².",
              "easy", unit="m²")


def pa_parallelogram(p: Pool):
    b, h = p.rng.randint(4, 25), p.rng.randint(3, 15)
    slant = h + p.rng.randint(1, 4)
    p.numeric(f"A parallelogram has a base of {b} cm, a perpendicular height of {h} cm and slanting sides of {slant} cm. What is its area?",
              b * h,
              f"Area of a parallelogram = base × perpendicular height = {b} × {h} = {b * h} cm². The slanting side is not used for the area.",
              "medium", unit="cm²")


def pa_fence_cost(p: Pool):
    l, w = p.rng.randint(10, 40), p.rng.randint(8, 30)
    rate = p.rng.choice([500, 800, 1_000, 1_500, 2_000])
    perim = 2 * (l + w)
    p.numeric(f"A plot of land in {p.rng.choice(CITIES)} is a rectangle {l} m by {w} m. Fencing costs {naira(rate)} per metre. How much will it cost to fence the whole plot?",
              perim * rate,
              f"The fence goes round the plot, so find the perimeter: 2 × ({l} + {w}) = {perim} m. Cost = {perim} × {naira(rate)} = {naira(perim * rate)}.",
              "hard", unit="naira")


def pa_square_side(p: Pool):
    s = p.rng.randint(3, 20)
    p.numeric(f"A square tile has an area of {s * s} cm². How long is one side?",
              s,
              f"Area of a square = side × side. Which number times itself gives {s * s}? {s} × {s} = {s * s}, so each side is {s} cm.",
              "medium", unit="cm")


def pa_concepts(p: Pool):
    p.mcq("The perimeter of a shape is...",
          "the total distance round its edge", ["the space it covers", "its longest side", "length × width"],
          "Perimeter is the distance all the way round a shape, measured in units of length such as m or cm. Area is the space a shape covers, measured in square units.",
          "easy")
    p.mcq("Which unit is used for the area of a football field?",
          "square metres (m²)", ["metres (m)", "litres", "kilograms (kg)"],
          "Area is measured in square units. For a field, square metres (m²) are suitable.",
          "easy")
    p.mcq("What is the formula for the area of a parallelogram?",
          "base × perpendicular height", ["2 × (base + height)", "½ × base × slanting side", "base + height"],
          "A parallelogram can be cut and rearranged into a rectangle with the same base and the same perpendicular height, so its area is base × perpendicular height.",
          "medium")


def pa_square_perimeter_choice(p: Pool):
    side = p.rng.randint(3, 25)
    p.mcq(f"A square courtyard has sides of {side} m. What is its perimeter?",
          f"{4 * side} m", [f"{side * side} m", f"{2 * side} m", f"{side + 4} m"],
          f"A square has 4 equal sides, so perimeter = 4 × {side} = {4 * side} m. ({side} × {side} = {side * side} would be the area, in m².)",
          "easy")


def pa_rect_area_choice(p: Pool):
    l, w = p.rng.randint(5, 30), p.rng.randint(2, 15)
    if l == w or l * w == 2 * (l + w):
        raise ValueError("ambiguous")
    p.mcq(f"A rectangular notice board is {l} cm long and {w} cm wide. What is its area?",
          f"{l * w} cm²", [f"{2 * (l + w)} cm²", f"{l + w} cm²", f"{l * w} cm"],
          f"Area = length × width = {l} × {w} = {l * w} cm². Area is in square units (cm²), not cm.",
          "easy")


def pa_circle(p: Pool):
    r = p.rng.choice([7, 14, 21, 28, 35])
    c = Fraction(2 * 22 * r, 7)
    p.mcq(f"A round table top has a radius of {r} cm. Taking π = 22/7, what is its circumference?",
          f"{fmt(c)} cm", [f"{fmt(Fraction(22 * r, 7))} cm", f"{fmt(Fraction(22 * r * r, 7))} cm", f"{fmt(c * 2)} cm"],
          f"Circumference = 2πr = 2 × 22/7 × {r} = {fmt(c)} cm. (πr² would give the area, not the distance round.)",
          "medium")


# ---------------------------------------------------------------------------
# Lesson 8: Angles (JSS 1)
# ---------------------------------------------------------------------------

def an_straight_line(p: Pool):
    a = p.rng.randint(25, 155)
    p.numeric(f"Two angles sit side by side on a straight line. One of them is {a}°. What is the other?",
              180 - a,
              f"Angles on a straight line add up to 180°. 180° − {a}° = {180 - a}°.",
              "easy", unit="°")


def an_at_point(p: Pool):
    a, b = p.rng.randint(60, 140), p.rng.randint(50, 120)
    c = 360 - a - b
    if c <= 10:
        raise ValueError("too small")
    p.numeric(f"Three angles meet at a point. Two of them are {a}° and {b}°. What is the third?",
              c,
              f"Angles at a point add up to 360°. 360° − {a}° − {b}° = {c}°.",
              "easy", unit="°")


def an_straight_x(p: Pool):
    k = p.rng.randint(2, 4)
    x = p.rng.randint(15, 179 // (k + 1))
    rest = 180 - (k + 1) * x
    if rest <= 0:
        raise ValueError("no room")
    p.numeric(f"On a straight line, three angles are x°, {k}x° and {rest}°. Find x.",
              x,
              f"They add up to 180°: x + {k}x + {rest} = 180, so {k + 1}x = {180 - rest} and x = {180 - rest} ÷ {k + 1} = {x}.",
              "hard", unit="°")


def an_vertically_opposite(p: Pool):
    a = p.rng.randint(20, 160)
    if a == 90:
        raise ValueError("all equal")
    p.mcq(f"Two straight lines cross. One of the four angles formed is {a}°. What is the angle vertically opposite it?",
          f"{a}°", [f"{180 - a}°", f"{360 - a}°", f"{90 - a if a < 90 else a - 90}°"],
          f"Vertically opposite angles are equal, so the angle opposite {a}° is also {a}°. (The angles next to it are {180 - a}°, because they are on a straight line with it.)",
          "easy")


def an_types(p: Pool):
    a = p.rng.choice([p.rng.randint(5, 85), p.rng.randint(95, 175), p.rng.randint(185, 355)])
    if a < 90:
        correct = "acute"
    elif a < 180:
        correct = "obtuse"
    else:
        correct = "reflex"
    p.mcq(f"What type of angle is {a}°?",
          correct, [t for t in ["acute", "obtuse", "reflex", "right angle"] if t != correct],
          "An acute angle is less than 90°, a right angle is exactly 90°, an obtuse angle is between 90° and 180°, and a reflex angle is between 180° and 360°. "
          f"{a}° is {correct}.",
          "easy")


def an_parallel(p: Pool):
    a = p.rng.randint(35, 145)
    kind, correct, why = p.rng.choice([
        ("alternate", f"{a}°", "Alternate angles (a Z shape between parallel lines) are equal."),
        ("corresponding", f"{a}°", "Corresponding angles (an F shape on parallel lines) are equal."),
        ("co-interior", f"{180 - a}°", "Co-interior angles (a C or U shape between parallel lines) add up to 180°."),
    ])
    if a == 90:
        raise ValueError("all equal")
    wrong = [f"{180 - a}°" if correct == f"{a}°" else f"{a}°", f"{360 - a}°", f"{abs(90 - a)}°"]
    p.mcq(f"A straight line crosses two parallel lines. One angle is {a}°. What is the size of the angle {kind} to it?",
          correct, wrong, f"{why} So the angle is {correct}.", "medium")


def an_concepts(p: Pool):
    p.mcq("Angles at a point add up to...",
          "360°", ["180°", "90°", "270°"],
          "A full turn is 360°, so the angles round a point add up to 360°. Angles on a straight line add up to 180°.",
          "easy")


# ---------------------------------------------------------------------------
# Lesson 9: Mean, median, mode and range (JSS 3)
# ---------------------------------------------------------------------------

def _single_mode_data(rng, n, lo, hi):
    while True:
        data = [rng.randint(lo, hi) for _ in range(n)]
        c = Counter(data).most_common()
        if c[0][1] >= 2 and (len(c) == 1 or c[0][1] > c[1][1]):
            return data, c[0][0]


def ct_mean(p: Pool):
    n = p.rng.randint(5, 8)
    while True:
        data = [p.rng.randint(30, 95) for _ in range(n)]
        if sum(data) % n == 0:
            break
    m = sum(data) // n
    p.numeric(f"In a JSS 3 class test, {n} pupils scored: {join(data)}. What is the mean score?",
              m,
              f"Mean = sum of the scores ÷ number of scores = ({' + '.join(map(str, data))}) ÷ {n} = {sum(data)} ÷ {n} = {m}.",
              "easy")


def ct_median(p: Pool):
    n = p.rng.choice([5, 7, 9])
    data = [p.rng.randint(1, 30) for _ in range(n)]
    s = sorted(data)
    p.numeric(f"Find the median of: {join(data)}",
              s[n // 2],
              f"Arrange in order first: {join(s)}. There are {n} numbers, so the median is number {n // 2 + 1} in the list: {s[n // 2]}.",
              "medium")


def ct_median_even(p: Pool):
    n = p.rng.choice([6, 8])
    data = [p.rng.randint(1, 40) for _ in range(n)]
    s = sorted(data)
    a, b = s[n // 2 - 1], s[n // 2]
    med = Fraction(a + b, 2)
    p.numeric(f"Find the median of: {join(data)}",
              med,
              f"Arrange in order: {join(s)}. There are {n} numbers, so there are two middle numbers, {a} and {b}. Median = ({a} + {b}) ÷ 2 = {fmt(med)}.",
              "hard", tolerance=0.001)


def ct_mode(p: Pool):
    data, m = _single_mode_data(p.rng, p.rng.randint(8, 12), 36, 44)
    p.numeric(f"The shoe sizes of some JSS 1 pupils are: {join(data)}. What is the mode?",
              m,
              f"The mode is the value that occurs most often. {m} occurs {data.count(m)} times, more than any other size.",
              "easy")


def ct_range(p: Pool):
    city = p.rng.choice(CITIES)
    data = [p.rng.randint(22, 38) for _ in range(7)]
    if max(data) == min(data):
        raise ValueError("no spread")
    p.numeric(f"The highest daily temperatures in {city} for a week, in °C, were: {join(data)}. What is the range?",
              max(data) - min(data),
              f"Range = highest − lowest = {max(data)} − {min(data)} = {max(data) - min(data)} °C.",
              "easy", unit="°C")


def ct_missing(p: Pool):
    n = p.rng.randint(4, 6)
    mean = p.rng.randint(8, 20)
    known = [p.rng.randint(mean - 6, mean + 6) for _ in range(n - 1)]
    missing = mean * n - sum(known)
    if missing <= 0:
        raise ValueError("negative")
    p.numeric(f"The mean of {n} numbers is {mean}. {n - 1} of them are {join(known)}. What is the missing number?",
              missing,
              f"Total of all {n} numbers = mean × {n} = {mean} × {n} = {mean * n}. Total of the known ones = {sum(known)}. Missing number = {mean * n} − {sum(known)} = {missing}.",
              "hard")


def ct_concepts(p: Pool):
    p.mcq("Which average is the middle value when the data is arranged in order?",
          "The median", ["The mean", "The mode", "The range"],
          "The median is the middle value of data arranged in order. The mean is total ÷ number of values; the mode is the most common value; the range is a spread, not an average.",
          "easy")
    p.mcq("What must you do first to find the median?",
          "Arrange the numbers in order", ["Add all the numbers", "Find the most common number", "Subtract the smallest from the largest"],
          "The median is the middle value of ordered data, so you must arrange the numbers in order of size first.",
          "easy")
    p.mcq("The range of a set of data tells you...",
          "how spread out the data is", ["the most common value", "the middle value", "the total of the data"],
          "Range = highest value − lowest value. It measures how spread out the data is, not where the middle is.",
          "medium")


def ct_median_choice(p: Pool):
    while True:
        data = [p.rng.randint(1, 30) for _ in range(7)]
        s = sorted(data)
        med = s[3]
        mean = Fraction(sum(data), 7)
        if data[3] != med and mean != med and max(data) != med:
            break
    p.mcq(f"What is the median of {join(data)}?",
          fmt(med), [fmt(data[3]), fmt(mean), fmt(max(data))],
          f"Arrange the numbers in order first: {join(s)}. There are 7 numbers, so the median is the 4th: {med}. "
          f"Taking the middle of the list as it was given ({data[3]}) is a common mistake.",
          "medium")


def ct_mode_choice(p: Pool):
    data, m = _single_mode_data(p.rng, p.rng.randint(8, 11), 1, 12)
    f = data.count(m)
    others = [fmt(f) if f != m else fmt(m + 1), fmt(max(data)) if max(data) != m else fmt(min(data)), fmt(sorted(data)[len(data) // 2])]
    p.mcq(f"Find the mode of: {join(data)}",
          fmt(m), others,
          f"The mode is the value that appears most often. {m} appears {f} times, more than any other value, so the mode is {m}. "
          f"({f} is how many times it appears, not the mode itself.)",
          "easy")


def ct_mean_choice(p: Pool):
    n = 5
    while True:
        data = [p.rng.randint(2, 20) for _ in range(n)]
        if sum(data) % n == 0 and len(set(data)) == n:
            break
    m = sum(data) // n
    s = sorted(data)
    p.mcq(f"What is the mean of {join(data)}?",
          fmt(m), [fmt(s[2]) if s[2] != m else fmt(m + 1), fmt(sum(data)), fmt(max(data) - min(data)) if max(data) - min(data) != m else fmt(m + 2)],
          f"Mean = total ÷ number of values = {sum(data)} ÷ {n} = {m}.",
          "easy")


# ---------------------------------------------------------------------------
# Lesson 10: Pie charts (JSS 3)
# ---------------------------------------------------------------------------

PIE_TOTALS = [36, 40, 45, 60, 72, 90, 120, 180, 360]


def _pie_data(rng):
    total = rng.choice(PIE_TOTALS)
    unit = 360 // total
    while True:
        parts = sorted(rng.sample(range(1, total), 3))
        values = [parts[0], parts[1] - parts[0], parts[2] - parts[1], total - parts[2]]
        if min(values) >= 2 and len(set(values)) == 4:
            return total, unit, values


PIE_CONTEXTS = [
    ("pupils' favourite food in a JSS 2 class", ["jollof rice", "amala and ewedu", "pounded yam", "beans and plantain"]),
    ("ways pupils come to school", ["walking", "keke (tricycle)", "bus", "car"]),
    ("a family's monthly spending", ["food", "rent", "transport", "school fees"]),
]


def pie_angle(p: Pool):
    total, unit, values = _pie_data(p.rng)
    label, items = p.rng.choice(PIE_CONTEXTS)
    k = p.rng.randrange(4)
    angle = Fraction(values[k] * 360, total)
    table = "; ".join(f"{item}: {v}" for item, v in zip(items, values, strict=True))
    p.numeric(f"A pie chart shows {label} ({table}). What angle should the sector for {items[k]} have?",
              angle,
              f"Total = {total}. Angle = value ÷ total × 360° = {values[k]} ÷ {total} × 360° = {fmt(angle)}°.",
              "medium", unit="°")


def pie_value_from_angle(p: Pool):
    total = p.rng.choice([60, 72, 90, 120, 180, 240])
    angle = p.rng.choice([a for a in (30, 45, 60, 72, 90, 120, 150) if (a * total) % 360 == 0])
    value = angle * total // 360
    p.numeric(f"In a pie chart of {total} pupils, the sector for pupils who walk to school has an angle of {angle}°. How many pupils walk to school?",
              value,
              f"Number = angle ÷ 360° × total = {angle} ÷ 360 × {total} = {value}.",
              "medium")


def pie_total(p: Pool):
    angle = p.rng.choice([30, 40, 45, 60, 72, 90])
    value = p.rng.randint(3, 20)
    total = value * 360 // angle
    if value * 360 % angle:
        raise ValueError("not whole")
    p.numeric(f"In a pie chart, {value} pupils are shown by a sector of {angle}°. How many pupils are shown in the whole pie chart?",
              total,
              f"{angle}° stands for {value} pupils, so 1° stands for {value}/{angle} pupils, and 360° stands for {value} × 360 ÷ {angle} = {total} pupils.",
              "hard")


def pie_concepts(p: Pool):
    p.mcq("The angles of all the sectors in a pie chart add up to...",
          "360°", ["180°", "100°", "90°"],
          "A pie chart is a whole circle, and the angles at the centre of a circle add up to 360°.",
          "easy")
    p.mcq("A sector of a pie chart has an angle of 90°. What fraction of the whole does it show?",
          "1/4", ["1/2", "1/3", "1/9"],
          "90° out of 360° is 90/360 = 1/4 of the whole.",
          "easy")
    p.mcq("To find the angle for one item in a pie chart, you work out...",
          "(item's value ÷ total) × 360°", ["(total ÷ item's value) × 360°", "item's value × 360°", "(item's value ÷ 360) × total"],
          "Each item gets the same share of 360° as its share of the total: (value ÷ total) × 360°.",
          "medium")


def pie_fraction(p: Pool):
    angle = p.rng.choice([30, 40, 45, 60, 72, 120, 135, 150, 240])
    f = Fraction(angle, 360)
    correct = _frac(f)
    p.mcq(f"A sector of a pie chart has an angle of {angle}°. What fraction of the whole is it?",
          correct, [f"{angle}/100", _frac(Fraction(angle, 180)) if angle < 180 else "1/2", f"1/{angle}"],
          f"Fraction = {angle}/360. Divide the top and bottom by {gcd(angle, 360)}: {correct}.",
          "medium")


def pie_largest(p: Pool):
    total, unit, values = _pie_data(p.rng)
    label, items = p.rng.choice(PIE_CONTEXTS)
    big = values.index(max(values))
    angle = Fraction(values[big] * 360, total)
    table = "; ".join(f"{item}: {v}" for item, v in zip(items, values, strict=True))
    p.mcq(f"A pie chart shows {label} ({table}). Which item has the largest sector?",
          items[big], [i for i in items if i != items[big]],
          f"The largest value gets the largest sector: {items[big]}, with {values[big]} out of {total}, an angle of {fmt(angle)}°.",
          "easy")


# ---------------------------------------------------------------------------
# Lessons
# ---------------------------------------------------------------------------

LESSONS = [
    ("ng-jss-maths-whole-numbers", "whole", "Whole numbers and place value",
     [wn_digit_value, wn_place_name, wn_words_to_figures, wn_compare, wn_population_sum, wn_difference, wn_millions_count]),
    ("ng-jss-maths-fractions", "fractions", "Fractions, decimals and percentages",
     [fr_percent_of, fr_to_percent, fr_to_decimal, fr_equivalent, fr_order, fr_simplest, fr_percent_to_fraction]),
    ("ng-jss-maths-profit-interest", "money", "Profit, loss, simple interest and discount",
     [tr_profit_percent, tr_loss, tr_simple_interest, tr_discount, tr_commission, tr_concepts, tr_bill, tr_selling_price]),
    ("ng-jss-maths-approximation", "approx", "Approximation: rounding and significant figures",
     [ap_nearest, ap_decimal_places, ap_sig_figs, ap_sig_fig_count, ap_estimate, ap_round_money]),
    ("ng-jss-maths-simplifying-expressions", "expressions", "Simplifying algebraic expressions",
     [al_collect, al_coefficient, al_expand, al_expand_simplify, al_substitute, al_word, al_like_terms]),
    ("ng-jss-maths-simple-equations", "equations", "Simple equations",
     [eq_one_step, eq_two_step, eq_both_sides, eq_word, eq_first_step, eq_check, eq_divide]),
    ("ng-jss-maths-perimeter-area", "area", "Perimeter and area of plane shapes",
     [pa_rect_perimeter, pa_rect_area, pa_parallelogram, pa_fence_cost, pa_square_side, pa_concepts, pa_circle,
      pa_square_perimeter_choice, pa_rect_area_choice]),
    ("ng-jss-maths-angles", "angles", "Angles on a line, at a point and with parallel lines",
     [an_straight_line, an_at_point, an_straight_x, an_vertically_opposite, an_types, an_parallel, an_concepts]),
    ("ng-jss-maths-averages", "averages", "Mean, median, mode and range",
     [ct_mean, ct_median, ct_median_even, ct_mode, ct_range, ct_missing, ct_concepts, ct_mean_choice,
      ct_median_choice, ct_mode_choice]),
    ("ng-jss-maths-pie-charts", "pie", "Pie charts",
     [pie_angle, pie_value_from_angle, pie_total, pie_concepts, pie_fraction, pie_largest]),
]
