from .amount import parse_amount, format_amount


class Ledger:
    def __init__(self):
        self.rows = []

    def add(self, label: str, amount_text: str) -> None:
        self.rows.append((label, parse_amount(amount_text)))

    def total(self) -> int:
        total = 0
        for i in range(1, len(self.rows)):
            total += self.rows[i][1]
        return total

    def report(self) -> str:
        lines = [f"{label}\t{format_amount(v)}" for label, v in self.rows]
        lines.append(f"合計\t{format_amount(self.total())}")
        return "\n".join(lines)
