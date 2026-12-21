"""Conservative 2D wheel-arch shadow cue. Not a ride-height or suspension measurement."""

import cv2 as cv
import numpy as np

cv.setNumThreads(1)


def check(im):
    if min(im.size) < 340:
        return None
    # Hough peaks can change after JPEG compression. Require agreement at two
    # resolutions on the same arch, rather than trusting one candidate circle.
    votes = []
    for limit in (640, 720, 760, 800):
        size = tuple(round(v * limit / max(im.size)) for v in im.size)
        cue = _single(im.resize(size).convert("L"))
        if cue:
            votes.append(cue)
    if not votes:
        return None
    neighbors = [
        [
            q
            for q in votes
            if abs(q["x"] - p["x"]) < 0.075 and abs(q["y"] - p["y"]) < 0.035
        ]
        for p in votes
    ]
    best = max(neighbors, key=len)
    if len(best) < 2:
        return None
    return {
        "type": "tight_arch",
        **{
            k: round(float(np.median([v[k] for v in best])), 4)
            for k in ("x", "y", "width")
        },
    }


def _single(small):
    w, h = small.size
    if min(w, h) < 340:
        return None
    gray = np.asarray(small)
    circles = cv.HoughCircles(
        cv.GaussianBlur(gray, (7, 7), 1.5),
        cv.HOUGH_GRADIENT,
        1.2,
        min(w, h) * 0.08,
        param1=80,
        param2=70,
        minRadius=round(min(w, h) * 0.11),
        maxRadius=round(min(w, h) * 0.38),
    )
    if circles is None:
        return None
    for x, y, r in circles[0, :12]:
        # Require a large, almost complete candidate rim, a dark tire band and a visible light arch.
        if min(x, w - 1 - x, y, h - 1 - y) < 1.16 * r:
            continue
        theta = np.linspace(0, 2 * np.pi, 96, endpoint=False)
        radii = r * np.linspace(0.70, 1.15, 46)
        pixels = gray[
            np.rint(y + np.outer(np.sin(theta), radii)).astype(int),
            np.rint(x + np.outer(np.cos(theta), radii)).astype(int),
        ]
        if (
            np.mean(pixels[:, 24:30] < 88) < 0.75
            or np.mean(pixels[:, :26].max(1) > 95) < 0.35
        ):
            continue
        # In the upper arc look for the dark gap between the painted arch and tire sidewall.
        radius = np.arange(int(0.85 * r), int(1.62 * r))
        angles = np.linspace(-0.32, 0.32, 23)
        xx = np.rint(x + np.outer(np.sin(angles), radius)).astype(int)
        yy = np.rint(y - np.outer(np.cos(angles), radius)).astype(int)
        if yy.min() < 0:
            continue
        bands = []
        peaks = []
        for line in gray[yy, xx].astype(float):
            grad = line[4:] - line[:-4]
            edge = int(grad.argmax() + 2)
            if (
                edge < 14
                or edge + 7 >= len(line)
                or grad.max() < 65
                or np.median(line[edge + 2 : edge + 7]) < 100
            ):
                continue
            shadow = line[edge - 11 : edge - 1]
            valley = edge - 11 + int(shadow.argmin())
            floor = line[valley]
            if floor > 60:
                continue
            # Last transition from dark void to lighter tire, going radially inward.
            candidates = np.where(
                (line[: valley - 1] > floor + 11)
                & (line[1:valley] > floor + 9)
                & (line[: valley - 1] < 95)
            )[0]
            if len(candidates) == 0:
                continue
            inner = int(candidates[-1])
            width = edge - inner
            if width > r * 0.25 or radius[edge] < 1.00 * r:
                continue
            bands.append(width / r)
            peaks.append(radius[edge])
        if len(bands) >= 14 and np.median(bands) < 0.115 and np.std(peaks) < 0.065 * r:
            return {
                "type": "tight_arch",
                "x": round(float(x / w), 4),
                "y": round(float((y - np.median(peaks)) / h), 4),
                "width": round(float(r * 0.6 / w), 4),
            }
    return None
