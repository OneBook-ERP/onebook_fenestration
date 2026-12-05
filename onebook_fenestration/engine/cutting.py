"""1D cutting optimizer: waste-minimizing bar packing with kerf, end trim, and rest. Pure Python."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Piece:
	length: float
	label: str


@dataclass(frozen=True)
class BarPlan:
	bar_length: float
	pieces: tuple[Piece, ...]
	used_mm: float
	remainder_mm: float
	is_rest: bool
	trim_mm: float = 0.0


@dataclass
class CuttingResult:
	bars: list[BarPlan]
	unplaced: list[Piece]


def optimize(
	pieces: list[Piece],
	bar_lengths: list[float],
	kerf: float = 10.0,
	min_rest: float = 500.0,
	bar_trim_mm: float = 0.0,
) -> CuttingResult:
	"""Pack cut pieces into stock bars minimizing waste, honoring kerf and bar end trim."""
	lengths = sorted(set(bar_lengths))
	trim = max(0.0, float(bar_trim_mm or 0.0))
	longest = lengths[-1] if lengths else 0.0
	usable_longest = max(0.0, longest - trim)
	sorted_pieces = sorted(pieces, key=lambda p: (-p.length, p.label))

	unplaced: list[Piece] = []
	placeable: list[Piece] = []
	for piece in sorted_pieces:
		if not lengths or piece.length + kerf > usable_longest:
			unplaced.append(piece)
		else:
			placeable.append(piece)

	if not placeable:
		return CuttingResult([], unplaced)

	# Baseline: FFD Best-Fit against longest bar (wins ties for deterministic stability).
	candidates = [_pack_ffd_best_fit(placeable, lengths, longest, kerf, min_rest, trim)]

	# When multiple stock lengths exist, evaluate target-length packing and min-waste packing
	# to avoid trapping pieces in oversized bars that produce extra scrap.
	if len(lengths) > 1:
		for target_len in lengths:
			if target_len < longest:
				candidates.append(
					_pack_ffd_best_fit(placeable, lengths, target_len, kerf, min_rest, trim, longest)
				)
		candidates.append(_pack_min_waste_delta(placeable, lengths, kerf, min_rest, trim))

	best_bars = min(candidates, key=lambda bars: _plan_score(bars))
	return CuttingResult(best_bars, unplaced)


def _plan_score(bars: list[BarPlan]) -> tuple[float, float, int]:
	scrap_mm = sum(b.remainder_mm for b in bars if not b.is_rest)
	kerf_mm = sum(b.used_mm - sum(p.length for p in b.pieces) for b in bars)
	trim_mm = sum(b.trim_mm for b in bars)
	bar_mm = sum(b.bar_length for b in bars)
	return (round(scrap_mm + kerf_mm + trim_mm, 3), round(bar_mm, 3), len(bars))


def _pack_ffd_best_fit(
	placeable: list[Piece],
	lengths: list[float],
	target_length: float,
	kerf: float,
	min_rest: float,
	trim: float,
	fallback_length: float | None = None,
) -> list[BarPlan]:
	open_bars: list[tuple[list[Piece], float]] = []
	for piece in placeable:
		target_usable = max(0.0, target_length - trim)
		max_len = (
			target_length if piece.length + kerf <= target_usable else (fallback_length or target_length)
		)
		best_idx = None
		best_rem = None
		for idx, (bar, cap) in enumerate(open_bars):
			usable_cap = max(0.0, cap - trim)
			rem = usable_cap - _used(bar, kerf) - piece.length - kerf
			if rem >= 0 and (best_rem is None or rem < best_rem):
				best_idx, best_rem = idx, rem
		if best_idx is None:
			open_bars.append(([piece], max_len))
		else:
			open_bars[best_idx][0].append(piece)
	return [_plan(bar, lengths, kerf, min_rest, trim) for bar, _cap in open_bars]


def _pack_min_waste_delta(
	placeable: list[Piece],
	lengths: list[float],
	kerf: float,
	min_rest: float,
	trim: float,
) -> list[BarPlan]:
	longest = lengths[-1]
	open_bars: list[list[Piece]] = []
	for piece in placeable:
		best_bar = None
		best_key = None
		for bar in open_bars:
			new_used = _used(bar, kerf) + piece.length + kerf
			fit_len = next((length for length in lengths if length - trim >= new_used), None)
			if fit_len is None:
				continue
			rem = (fit_len - trim) - new_used
			# Prefer exact/tight fit on a smaller stock bar over expanding to a larger bar.
			key = (rem, fit_len)
			if best_key is None or key < best_key:
				best_bar, best_key = bar, key
		if best_bar is None:
			if piece.length + kerf <= max(0.0, longest - trim):
				open_bars.append([piece])
		else:
			best_bar.append(piece)
	return [_plan(bar, lengths, kerf, min_rest, trim) for bar in open_bars]


def wastage(result: CuttingResult, kg_per_m: float) -> dict:
	bars: dict[float, int] = {}
	for bar in result.bars:
		bars[bar.bar_length] = bars.get(bar.bar_length, 0) + 1
	bar_mm = sum(b.bar_length for b in result.bars)
	kerf_mm = sum(b.used_mm - sum(p.length for p in b.pieces) for b in result.bars)
	trim_mm = sum(b.trim_mm for b in result.bars)
	cut_mm = sum(b.used_mm for b in result.bars) - kerf_mm
	rest_mm = sum(b.remainder_mm for b in result.bars if b.is_rest)
	scrap_mm = sum(b.remainder_mm for b in result.bars if not b.is_rest)
	waste_mm = scrap_mm + kerf_mm + trim_mm
	return {
		"bars": bars,
		"bar_count": len(result.bars),
		"pieces": sum(len(b.pieces) for b in result.bars),
		"bar_mm": round(bar_mm, 3),
		"cut_mm": round(cut_mm, 3),
		"kerf_mm": round(kerf_mm, 3),
		"trim_mm": round(trim_mm, 3),
		"rest_mm": round(rest_mm, 3),
		"waste_mm": round(waste_mm, 3),
		"kg_bars": round(bar_mm / 1000 * kg_per_m, 3),
		"kg_used": round(cut_mm / 1000 * kg_per_m, 3),
		"waste_pct_incl_rest": _pct(waste_mm + rest_mm, bar_mm),
		"waste_pct_excl_rest": _pct(waste_mm, bar_mm),
		"kg_per_m": kg_per_m,
	}


def _pct(part: float, whole: float) -> float:
	return round(part / whole * 100, 2) if whole else 0.0


def _used(bar: list[Piece], kerf: float) -> float:
	return sum(p.length for p in bar) + kerf * len(bar)


def _plan(bar: list[Piece], lengths: list[float], kerf: float, min_rest: float, trim: float = 0.0) -> BarPlan:
	used = round(_used(bar, kerf), 3)
	bar_length = next(length for length in lengths if round(length - trim, 3) >= used)
	remainder = round(bar_length - trim - used, 3)
	return BarPlan(bar_length, tuple(bar), used, remainder, remainder >= min_rest, trim_mm=round(trim, 3))
