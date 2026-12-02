import sys, os, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", ".claude", "skills", "colagem", "engine"))
from colagem import *

OUT = os.path.join(HERE, "saida", "a-era-do-salgadinho-acabou.mp4")
F = lambda n: os.path.join(HERE, "fotos", "cut", n + ".png")
B = lambda n: os.path.join(HERE, "fotos_br", "cut", n + ".png")
BR = lambda n: os.path.join(HERE, "fotos_br", "raw", n + ".jpg")
CX = 1230

# ---------------- fotos reais recortadas (Wikimedia Commons, ver fotos/creditos.txt)
bag_big = photo(B("ruffles_2"), h=580, seed=3, color=True)
bag_mid = photo(B("ruffles_2"), h=480, seed=4, color=True)
bag_sm = photo(F("cheetos_3"), h=300, seed=5, color=True)
cheetos = photo(B("cheetos_2"), h=380, seed=17, color=True)
doritos = photo(B("doritos_2"), h=360, seed=20, color=True)
fandangos = photo(B("fandangos_3"), h=340, seed=21, color=True)
cebolitos = photo(B("cebolitos_3"), h=300, seed=22, color=True)
baconzitos = photo(B("baconzitos_2"), h=330, seed=23, color=True)
menino = photo(B("criancas_3"), h=420, seed=24)
festa_foto = photo(BR("festa_4"), w=520, seed=25)
mesa_foto = photo(BR("festa2_4"), w=380, seed=26)
lupa_anvisa = photo(BR("rotulo_0"), h=300, seed=27, color=True, crop=(.69, .02, .99, .98))
materia = photo(BR("rotulo_4"), w=520, seed=28)
gondola = photo(BR("gondola_2"), w=900, seed=29)
pringles = doritos
pringles2 = baconzitos
crown_img = photo(F("crown_2"), h=240, seed=6, crop=(.27, 0, .58, .46))
chip_p = [photo(F("chip_0"), h=120 + 25 * (i % 3), seed=40 + i, border=6) for i in range(8)]
bowl = photo(F("bowl_2"), w=560, seed=7)
party = photo(F("dance_1"), h=520, seed=8)
balloon_p = photo(F("balloons_2"), h=380, seed=9, crop=(0, 0, .6, 1))
apple_hand = photo(F("apple_1"), h=560, seed=10)
nuts = photo(F("nuts_1"), w=330, seed=11)
chickpeas = photo(F("chickpea_1"), w=300, seed=12)
carrots = photo(F("carrot2_1"), w=380, seed=13)
granola = photo(F("granola_0"), w=230, seed=14, alpha_cut=150)
almonds = photo(F("almond_0"), w=230, seed=15)
trash = photo(F("trash_2"), h=460, seed=16)
tapes = [tape(170, 52, seed=60 + i) for i in range(6)]
film_frames = [Image.open(B(n)).convert("RGBA") for n in ("ruffles_2", "cheetos_2", "fandangos_3", "doritos_2", "baconzitos_2", "cebolitos_3")]


def spin(speed):
    return lambda tl: {"rot": tl * speed}


def float_(amp=8, f=1.3):
    return lambda tl: {"dy": math.sin(tl * f * 2 * math.pi) * amp}


# ---------------- CENA 1: o rei
s1 = Scene(0, 4, "Décadas de 80 · 90 · 2000", "Durante décadas,", "ele reinou.",
           "Durante décadas, ele foi o rei.", ["REI."])
s1.add(
    Layer(newspaper(560, 400, 11, "O REI DAS PRATELEIRAS"), 1010, 300, 0.0, rot=-8, enter="pop", dur=.25),
    Layer(newspaper(520, 380, 12, "VENDAS RECORDE"), 1650, 820, 0.1, rot=6, enter="pop", dur=.25),
    Layer(sunburst(560, 20, 15), CX, 520, 0.2, enter="pop", dur=.4, path=spin(5), wobble=0, sfx=None),
    Layer(red_circle(270, 14), CX, 560, 0.4, enter="pop"),
    Layer(film_strip(1250, 160, 12, frames=film_frames), CX, 840, 0.55, rot=-14, enter="slide_r", dur=.45),
    Layer(bag_big, CX, 590, 0.8, rot=-5, enter="drop", dur=.4, path=float_(4, .7), wobble=.35),
    Layer(tapes[0], CX - 200, 330, 1.15, rot=-35, enter="pop", dur=.15, wobble=0, sfx=None),
    Layer(crown_img, CX + 10, 300, 1.45, wobble=.3, rot=9, enter="drop", dur=.35, sfx="pop", shake=5),
    Layer(chip_p[0], 1660, 330, 1.9, rot=20, enter="pop", path=spin(-12)),
    Layer(pringles, 930, 600, 1.0, rot=-12, enter="drop", wobble=.35),
    Layer(cheetos, 1610, 640, 1.15, rot=10, enter="drop", wobble=.35),
    Layer(red_arrow(240, 17, .3), 1600, 170, 2.6, rot=200, enter="pop", wobble=1.2),
)

# ---------------- CENA 2: em toda festa
s2 = Scene(4, 8, "O rei da festa", "Crocante, barato", "e em toda festa.",
           "Crocante, barato e em toda festa.", ["FESTA."])
s2.add(
    Layer(torn_strip(1400, 230, 16, CREAM), CX, 620, 0.0, rot=-6, enter="slide_l", dur=.35),
    Layer(red_circle(260, 30), CX + 260, 470, 0.15, enter="pop"),
    Layer(bunting(1100, 170), CX, 130, 0.3, enter="drop", dur=.4),
    Layer(festa_foto, 1050, 470, 0.55, rot=-5, wobble=.3, enter="drop", dur=.4),
    Layer(menino, 1080, 800, 1.5, rot=3, enter="rise", dur=.4),
    Layer(fandangos, 1450, 330, 1.7, rot=14, enter="drop", wobble=.3),
    Layer(cebolitos, 1790, 560, 1.8, rot=-10, enter="drop"),
    Layer(mesa_foto, 1680, 330, 0.8, rot=6, enter="drop"),
    Layer(tapes[2], 880, 330, 1.3, rot=20, enter="pop", dur=.15, wobble=0, sfx=None),
    Layer(price_tag("R$ 1,99", 300, 170), 1760, 860, 1.9, rot=-12, enter="slap", shake=6),
    *[Layer(chip_p[3 + i], x, y, 2.2 + i * .12, rot=r0, enter="pop", path=spin(sp))
      for i, (x, y, r0, sp) in enumerate([(1300, 300, 10, 15), (1580, 560, -40, -11)])],
)

# ---------------- CENA 3: os alertas
s3 = Scene(8, 12, "Mas algo mudou", "Aí chegaram", "os alertas.",
           "Mas aí chegaram os alertas no rótulo.", ["ALERTAS"])
s3.add(
    Layer(materia, 1150, 850, 0.0, rot=5, enter="pop", dur=.25),
    Layer(torn_strip(1300, 200, 32, RED), CX + 60, 330, 0.1, rot=8, enter="slide_r", dur=.35),
    Layer(bag_mid, 1120, 580, 0.3, rot=-6, wobble=.35, enter="drop", dur=.4),
    Layer(ingredients_scrap(440, 520, 10), 1610, 600, 0.75, rot=4, enter="slide_r", dur=.4),
    Layer(tapes[3], 1600, 340, 1.05, rot=6, enter="pop", dur=.15, wobble=0, sfx=None),
    Layer(lupa_anvisa, 1180, 560, 1.6, rot=-6, enter="slap", shake=12),
    Layer(red_arrow(230, 27, .35), 1430, 380, 2.6, rot=170, enter="pop", wobble=1.0),
)


# ---------------- CENA 4: novos donos
def push_off(t0):
    def f(tl):
        d = tl - t0
        if d < 0: return {}
        return {"dx": d * 520, "dy": 900 * d * d - 60 * d, "rot": -d * 160}
    return f


s4 = Scene(12, 16, "Novos rivais", "A prateleira", "mudou de dono.",
           "E a prateleira ganhou novos donos.", ["NOVOS", "DONOS."])
s4.add(
    Layer(sunburst(580, 16, 41, CREAM), CX, 540, 0.0, enter="pop", dur=.4, path=spin(-4), wobble=0, sfx=None),
    Layer(gondola, CX, 560, 0.1, rot=-3, enter="slide_l", dur=.35),
    Layer(pringles2, 1800, 600, 0.3, rot=4, wobble=.3, enter="drop", path=push_off(1.9)),
    Layer(apple_hand, 1240, 440, 0.55, wobble=.3, enter="drop", dur=.4),
    Layer(nuts, 930, 700, 0.8, rot=-4, enter="drop"),
    Layer(chickpeas, 1500, 740, 0.95, rot=3, enter="drop"),
    Layer(carrots, 1000, 450, 1.1, rot=-20, enter="drop"),
    Layer(granola, 1250, 820, 1.25, rot=8, enter="pop"),
    Layer(almonds, 1640, 420, 1.4, rot=-6, enter="pop"),
    Layer(red_arrow(260, 47, .2), 1720, 840, 1.7, rot=-30, enter="pop", wobble=1.0),
    Layer(stamp("NOVOS DONOS", 520, 140, 48), 1260, 150, 2.5, rot=-5, enter="slap", shake=7),
)


# ---------------- CENA 5: acabou (coroa cai, saco vai pro lixo)
def crown_fall(t0):
    def f(tl):
        d = tl - t0
        if d < 0: return {}
        return {"dx": -d * 300, "dy": 1500 * d * d, "rot": d * 260}
    return f


def into_trash(t0, tx, ty):
    def f(tl):
        d = tl - t0
        if d < 0: return {}
        p = min(1, d / .55)
        k = p * p
        return {"dx": tx * p, "dy": ty * k - 160 * math.sin(math.pi * p), "rot": 140 * p, "scale": 1 - .45 * p}
    return f


s5 = Scene(16, 20, "Fim de uma era", "A era do salgadinho", "acabou.",
           "A era do salgadinho acabou.", ["ACABOU."])
s5.add(
    Layer(newspaper(620, 430, 51, "O FIM DE UMA ERA"), 1680, 280, 0.0, rot=7, enter="pop", dur=.25),
    Layer(sunburst(600, 22, 52, INK), CX, 540, 0.1, enter="pop", dur=.4, path=spin(3), wobble=0, sfx=None),
    Layer(red_circle(260, 53), 1560, 720, 0.25, enter="pop"),
    Layer(bag_big, 1030, 520, 0.4, rot=8, wobble=.35, enter="drop", dur=.4, path=into_trash(1.7, 520, 330)),
    Layer(crown_img, 1010, 200, 0.65, rot=-8, enter="drop", dur=.3, sfx="pop", path=crown_fall(1.1)),
    Layer(trash, 1560, 730, 0.9, rot=-3, wobble=.3, enter="drop", dur=.35, shake=4),
    Layer(stamp("ACABOU", 700, 230, 19), 1180, 860, 2.6, rot=-11, enter="slap", shake=14),
)

if __name__ == "__main__":
    v = Video([s1, s2, s3, s4, s5], 20.0, OUT)
    if len(sys.argv) > 1 and sys.argv[1] == "frames":
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        for t in [3.5, 7.5, 11.5, 15.0, 17.2, 19.0]:
            Image.fromarray(v.frame(int(t * FPS))).save(OUT.replace(".mp4", f"_t{t}.jpg"), quality=90)
        print("frames ok")
    else:
        v.render()
