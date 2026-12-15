"""Coat colours and markings per species for hae/quad_paint.paint_fur. Positions are metres in model space
(s forward, z up, x lateral); `mx(col, mask, hex)` blends a marking colour over the base coat."""
import numpy as np

from hae.quad_paint import lin, sm


def mx(col, mask, hexcol, k=1.0):
    t = np.clip(mask * k, 0, 1)
    return col + (lin(hexcol) - col) * t[:, None]


def wolf_marks(col, s, x, z, ver, leg, p, f2, clump, lin_):
    snout = sm(s, .72, .9)
    col = mx(col, snout * sm(.76 - z, -.04, .03), "#DDD2BB")
    col = mx(col, sm(s, .76, .9) * sm(z, .72, .76) * sm(.03 - x, 0, .03), "#3B332B", .8)
    col = mx(col, sm(s, .6, .78) * sm(x, .05, .09) * sm(.8 - z, 0, .06), "#E0D5BE", .8)
    col = mx(col, sm(s, .1, .45) * (1 - sm(s, .5, .65)) * sm(.52 - z, 0, .06) * sm(.12 - x, 0, .06), "#D2C6AE", .8)
    col = mx(col, (1 - sm(z, .06, .1)) * leg, "#2F261E", .9)
    col = mx(col, leg * sm(s, .1, .22) * (1 - sm(z, .26, .34)) * sm(.34 - z, -.2, .1), "#4C3F31", .45)
    col = mx(col, sm(-s, 1.0, 1.18), "#27211B", .85)
    col = mx(col, sm(-s, .5, .75) * (1 - sm(-s, 1.0, 1.1)) * sm(ver, .0, 1), "#5A4C3E", .35)
    return col


def deer_marks(col, s, x, z, ver, leg, p, f2, clump, lin_):
    col = mx(col, sm(-s, .47, .52) * sm(z, .82, .9) * sm(.08 - x, 0, .03), "#E6D9BC", .95)
    col = mx(col, sm(s, .32, .5) * sm(z, 1.1, 1.2) * (1 - sm(s, .88, .96)), "#4A2F1D", .65)
    col = mx(col, sm(s, .96, 1.1) * sm(1.4 - z, -.06, .03) * (1 - sm(x, .03, .05)), "#CDBA9A", .8)
    col = mx(col, sm(s, 1.0, 1.1) * sm(z, 1.4, 1.46) * sm(.025 - x, 0, .02), "#3A281C", .8)
    col = mx(col, sm(s, 1.17, 1.22), "#D8C9AC", .8)
    col = mx(col, sm(s, .58, .86) * sm(1.3 - z, 0, .06) * sm(.3 - x, 0, .08), "#D6C6A6", .5)
    col = mx(col, leg * (1 - sm(z, .26, .38)), "#4A3626", .85)
    col = mx(col, (1 - sm(z, .035, .06)) * leg, "#17120F", .95)
    col = mx(col, leg * sm(.55 - z, 0, .1) * (1 - sm(x, .06, .12)) * (1 - sm(z, .26, .4)), "#D8C8A6", .45)
    col = mx(col, ver * sm(clump, .8, .93) * (1 - sm(s, .5, .6)) * (1 - leg), "#C99A66", .35)
    return col


def rabbit_marks(col, s, x, z, ver, leg, p, f2, clump, lin_):
    col = mx(col, sm(-s, .41, .46) * sm(z, .24, .3), "#F0EBDD", .95)
    col = mx(col, sm(s, .17, .3) * (1 - sm(s, .38, .46)) * sm(z, .27, .33) * ver, "#A8714A", .6)
    col = mx(col, sm(s, .5, .58) * sm(.31 - z, -.03, .02), "#DDD0BA", .8)
    col = mx(col, sm(s, .5, .6) * sm(z, .31, .36) * sm(.03 - x, 0, .03), "#5A4A3A", .5)
    col = mx(col, leg * (1 - sm(z, .04, .08)), "#D8CCB6", .55)
    col = mx(col, (1 - sm(ver, .0, .35)) * (1 - leg), "#E2D8C4", .85)
    return col


def boar_marks(col, s, x, z, ver, leg, p, f2, clump, lin_):
    col = mx(col, sm(s, .84, 1.0) * sm(.56 - z, -.1, .05), "#80645A", .9)
    col = mx(col, sm(s, .96, 1.04), "#8C6A5E", .85)
    col = mx(col, sm(s, .66, .84) * sm(x, .05, .1) * sm(.58 - z, 0, .06), "#6A5848", .5)
    col = mx(col, sm(z, .45, .55) * sm(s, .84, .93) * sm(.03 - x, 0, .03), "#2B211B", .5)
    col = mx(col, (1 - sm(z, .035, .06)) * leg, "#14100D", .95)
    col = mx(col, sm(clump, .62, .88) * (1 - leg), "#6A5844", .55)
    return col


COATS = {
    "wolf": dict(back="#2A231D", flank="#76664F", belly="#DACFB6", leg="#B39B72", tip="#E0D2B0", back_z=.84, belly_z=.36, tail_s=-.5,
                 marks=wolf_marks, var=.5),
    "deer": dict(back="#7A4A2A", flank="#A06C40", belly="#D9C8A4", leg="#8A6444", tip="#E0B67A", back_z=1.1, belly_z=.52, tail_s=-.56,
                 marks=deer_marks, var=.3, scale=.9),
    "rabbit": dict(back="#6E5C48", flank="#8E7A60", belly="#E2D8C4", leg="#8E7A60", tip="#CDB890", back_z=.5, belly_z=.12, tail_s=-.4,
                   marks=rabbit_marks, scale=1.5, var=.3),
    "boar": dict(back="#2C231C", flank="#4A3C30", belly="#6A5A48", leg="#2A211B", tip="#8A7458", back_z=.86, belly_z=.3, tail_s=-.5,
                 marks=boar_marks, var=.5, scale=.8),
}
