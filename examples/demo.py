"""Small demo script used by ``pylens trace examples/demo.py``."""

from __future__ import annotations


def fib(n: int) -> int:
    if n < 2:
        return n
    return fib(n - 1) + fib(n - 2)


def main() -> int:
    values = [fib(i) for i in range(8)]
    total = sum(values)
    print("values =", values)
    print("total  =", total)
    return total


if __name__ == "__main__":
    main()
