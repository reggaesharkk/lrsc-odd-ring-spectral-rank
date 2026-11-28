"""Portable 99-sample operator-output codec; unrelated to the LRSC K11 proof.

The binary decoder and numerical metric import without NumPy. The encoder is
loaded lazily when requested because only encoding requires NumPy.
"""
from .decoder import decode
from .metric import relative_l2, passes, N, TOL

__all__ = ['Encoder', 'Selection', 'decode', 'relative_l2', 'passes', 'N', 'TOL']


def __getattr__(name):
    if name in ('Encoder', 'Selection'):
        from .encoder import Encoder, Selection
        return {'Encoder': Encoder, 'Selection': Selection}[name]
    raise AttributeError(name)
