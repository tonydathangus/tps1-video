"""Năm kiểu video."""
from __future__ import annotations


def get_style(name: str):
    if name == "nguoique":
        from .nguoique import NguoiQue
        return NguoiQue()
    if name == "neon":
        from .neon import Neon
        return Neon()
    if name == "vetay":
        from .vetay import VeTay
        return VeTay()
    if name == "bantin":
        from .bantin import BanTin
        return BanTin()
    if name == "dienanh":
        from .dienanh import DienAnh
        return DienAnh()
    raise ValueError(f"Không có kiểu '{name}'")


ALL = ("nguoique", "neon", "vetay", "bantin", "dienanh")
