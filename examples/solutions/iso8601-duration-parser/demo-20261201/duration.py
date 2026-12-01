import re

_NUM = r"(\d+(?:\.\d+)?)"
_WEEKS = re.compile(rf"^P{_NUM}W$")
_FULL = re.compile(rf"^P(?:{_NUM}D)?(?:T(?:{_NUM}H)?(?:{_NUM}M)?(?:{_NUM}S)?)?$")
_UNITS = (86400, 3600, 60, 1)


def parse_duration(text: str) -> float:
    match = _WEEKS.match(text)
    if match:
        return float(match.group(1)) * 604800
    match = _FULL.match(text)
    if not match or text in ("P",) or text.endswith("T"):
        raise ValueError(f"not a supported ISO 8601 duration: {text!r}")
    parts = match.groups()
    present = [i for i, p in enumerate(parts) if p is not None]
    if not present:
        raise ValueError(f"no components in duration: {text!r}")
    if any("." in parts[i] for i in present[:-1]):
        raise ValueError(f"only the last component may have a fraction: {text!r}")
    return sum(float(parts[i]) * _UNITS[i] for i in present)
