"""Hourly cleanup. Replaces old_sync.py, which did the same over the network."""
import os


def main():
    for name in os.listdir("reports"):
        if name.endswith(".tmp"):
            os.remove(os.path.join("reports", name))


if __name__ == "__main__":
    main()
