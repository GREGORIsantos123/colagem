"""Busca fotos livres no Wikimedia Commons e recorta o fundo (rembg).
uso: python fotos.py <pasta_saida> "chave=termo de busca" ...  [--n 3]
Gera <pasta>/raw/<chave>_<i>.jpg, <pasta>/cut/<chave>_<i>.png e <pasta>/creditos.txt
"""
import sys, os, json, io, time
import requests
from PIL import Image

UA = {"User-Agent": "colagem-video-tool/1.0 (educational)"}
API = "https://commons.wikimedia.org/w/api.php"


def search(term, n=3):
    p = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
         "gsrsearch": f"{term} filetype:bitmap", "gsrlimit": n * 3, "prop": "imageinfo",
         "iiprop": "url|extmetadata|mime", "iiurlwidth": 1200}
    r = requests.get(API, params=p, headers=UA, timeout=30).json()
    pages = sorted(r.get("query", {}).get("pages", {}).values(), key=lambda x: x.get("index", 0))
    out = []
    for pg in pages:
        ii = pg["imageinfo"][0]
        if ii.get("mime") not in ("image/jpeg", "image/png"): continue
        md = ii.get("extmetadata", {})
        out.append({"title": pg["title"], "url": ii.get("thumburl") or ii["url"],
                    "page": ii.get("descriptionurl"),
                    "author": md.get("Artist", {}).get("value", "?"),
                    "license": md.get("LicenseShortName", {}).get("value", "?")})
        if len(out) >= n: break
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    n = int(sys.argv[sys.argv.index("--n") + 1]) if "--n" in sys.argv else 3
    if "--n" in sys.argv: args.remove(str(n))
    root = args[0]
    os.makedirs(f"{root}/raw", exist_ok=True); os.makedirs(f"{root}/cut", exist_ok=True)
    from rembg import remove, new_session
    sess = new_session("isnet-general-use")
    cred = open(f"{root}/creditos.txt", "a", encoding="utf8")
    for spec in args[1:]:
        key, term = spec.split("=", 1)
        for i, it in enumerate(search(term, n)):
            try:
                b = requests.get(it["url"], headers=UA, timeout=60).content
                im = Image.open(io.BytesIO(b)).convert("RGB")
                im.save(f"{root}/raw/{key}_{i}.jpg", quality=92)
                cut = remove(im, session=sess)
                cut = cut.crop(cut.getbbox())
                cut.save(f"{root}/cut/{key}_{i}.png")
                cred.write(f"{key}_{i}\t{it['title']}\t{it['license']}\t{it['page']}\n")
                print("ok", key, i, it["title"])
            except Exception as e:
                print("falhou", key, i, e)
            time.sleep(.5)
    cred.close()


if __name__ == "__main__":
    main()
