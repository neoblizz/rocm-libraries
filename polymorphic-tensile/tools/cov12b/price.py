#!/usr/bin/env python3
"""Usage: in the masked P1 archive: python3 -B -m cov12b.price PLAN KERNELS PACKETS --power-cap-w 750 --cus 304."""

from unittest.mock import patch

from cov12b import fnuz
from model12 import pricing


if __name__ == '__main__':
    with patch.object(pricing, 'bind', fnuz.bind):
        pricing.main()
