from pathlib import Path

from app.money import cents

OUT = Path("reports")


def main():
    OUT.mkdir(exist_ok=True)
    (OUT / "nightly.txt").write_text(f"total {cents(0)}\n")


if __name__ == "__main__":
    main()
