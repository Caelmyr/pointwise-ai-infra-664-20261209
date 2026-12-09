"""Execute the Clock Bar line protocol."""
import sys
from clockbar.wire.service import run


def main():
    run(sys.stdin.buffer,sys.stdout)


if __name__ == '__main__':
    main()
