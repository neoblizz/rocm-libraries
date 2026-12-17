#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech_pins.py  # verify all four acquisition receipts."""

TIMES = {
    'measure.txt': '0d234b710efe61a911e839ad5b594d57a9362869e0cc9bffb09f31a502901e0a',
    'sk-measure.jsonl': '625a4bf9057c38103ae635c607d9eaa384f8bb08764d28623faf2d46a6e7d073',
}


if __name__ == '__main__':
    from codex_mech_id import identify

    print(identify()['evidence'])
