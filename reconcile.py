"""Reconcile normalized MYR receipts and orders offline."""
import argparse
import csv
from pathlib import Path
import re


def cents(value):
    if not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?", value):
        raise ValueError("Use positive MYR amounts with at most two decimal places")
    whole, _, fraction = value.partition(".")
    amount = int(whole) * 100 + int(fraction.ljust(2, "0"))
    if not amount:
        raise ValueError("Zero amount")
    return amount


def money(n):
    return f"{n // 100}.{n % 100:02d}"


def phone(value):
    if not value:
        return ""
    digits = re.sub(r"[ ()-]", "", value)
    if not re.fullmatch(r"(?:\+?60|0)1[0-9]{8,9}", digits):
        raise ValueError("Expected Malaysian mobile number or blank")
    return re.sub(r"^(?:\+?60|0)", "60", digits)


def rows(path, columns):
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        if next(reader, []) != columns:
            raise ValueError(f"{path.name}: expected {','.join(columns)}")
        for line, row in enumerate(reader, 2):
            if len(row) != len(columns):
                raise ValueError(f"{path.name}:{line}: wrong field count")
            yield [field.strip() for field in row]


def records(path):
    data, repeated = {}, []
    for key, total, number in rows(path, ["id", "amount", "phone"]):
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}", key):
            raise ValueError("Invalid ID")
        record = (cents(total), phone(number))
        if key in data:
            if data[key] != record:
                raise ValueError(f"Conflicting duplicate {key}")
            repeated.append(key)
        else:
            data[key] = record
    return data, repeated


def reconcile(receipts, orders, splits=()):
    available = {key: value[0] for key, value in receipts.items()}
    due = {key: value[0] for key, value in orders.items()}
    applied = []
    seen = set()

    def apply(r, o, amount, reason):
        if (r, o) in seen or r not in available or o not in due:
            raise ValueError("Repeated pair or unknown ID")
        if not 0 < amount <= min(available[r], due[o]):
            raise ValueError("Allocation exceeds balance")
        seen.add((r, o))
        available[r] -= amount
        due[o] -= amount
        applied.append((r, o, money(amount), reason))

    for r, o, value in splits:
        apply(r, o, cents(value), "manual")

    # Only suggest exact, mutually unique matches on untouched records.
    def index(data, balances):
        groups = {}
        for key, (amount, number) in data.items():
            if number and amount == balances[key]:
                groups.setdefault((amount, number), []).append(key)
        return groups

    left = index(receipts, available)
    right = index(orders, due)
    for pair, refs in left.items():
        candidates = right.get(pair, [])
        if len(refs) == len(candidates) == 1:
            apply(refs[0], candidates[0], pair[0], "proposed")
    return applied, available, due


def report(source, target):
    receipts, dup_r = records(source / "receipts.csv")
    orders, dup_o = records(source / "orders.csv")
    manual = source / "splits.csv"
    splits = rows(manual, ["receipt", "order", "amount"]) if manual.exists() else ()
    matches, available, due = reconcile(receipts, orders, splits)
    target.mkdir(parents=True, exist_ok=False)

    def write(name, headers, values):
        with (target / name).open("x", encoding="utf-8", newline="") as output:
            writer = csv.writer(output)
            writer.writerow(headers.split(","))
            writer.writerows(values)

    write("matches.csv", "receipt,order,amount,decision", matches)
    write("duplicates.csv", "source,id",
          [(kind, key) for kind, items in (("receipt", dup_r), ("order", dup_o)) for key in items])
    for kind, data, balance in [("receipts", receipts, available), ("orders", orders, due)]:
        write(kind + ".csv", "id,total,remaining,status",
              ((key, money(data[key][0]), money(n),
                "closed" if not n else "open" if n == data[key][0] else "partial")
               for key, n in balance.items()))

    def candidates():
        for order, outstanding in due.items():
            if not outstanding:
                continue
            options = []
            for ref, remaining in available.items():
                if not remaining:
                    continue
                number = receipts[ref][1]
                priority = (0 if number and number == orders[order][1] else
                            1 if remaining < receipts[ref][0] else 2)
                options.append((priority, ref, money(remaining)))
            for rank, ref, remaining in sorted(options):
                yield order, ref, remaining, ("phone", "partial", "open")[rank]

    write("candidates.csv", "order,receipt,remaining,reason", candidates())
    print(f"After proposals · unallocated MYR {money(sum(available.values()))}"
          f" · outstanding MYR {money(sum(due.values()))}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    try:
        report(**vars(parser.parse_args()))
    except (ValueError, OSError, csv.Error) as error:
        parser.exit(1, f"Stopped · {error}\n")
