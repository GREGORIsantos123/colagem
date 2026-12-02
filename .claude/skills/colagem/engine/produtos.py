"""Baixa fotos REAIS de embalagens de produtos (Open Food Facts) e recorta o fundo.
uso: python -I produtos.py <pasta> "chave=termo de busca" ... [--n 4]
Saída: <pasta>/raw/<chave>_<i>.jpg e <pasta>/cut/<chave>_<i>.png
"""
import sys, io, os, time
import requests
from PIL import Image

UA = {"User-Agent": "colagem-video-tool/1.0"}


def search(term, n):
    url = "https://world.openfoodfacts.org/cgi/search.pl"
    p = {"search_terms": term, "search_simple": 1, "action": "process", "json": 1,
         "page_size": 40, "fields": "product_name,brands,image_front_url"}
    r = requests.get(url, params=p, headers=UA, timeout=60).json()
    out = []
    for pr in r.get("products", []):
        u = pr.get("image_front_url")
        if u and term.split()[0].lower() in (pr.get("brands", "") + pr.get("product_name", "")).lower():
            out.append(u.replace(".400.jpg", ".full.jpg"))
        if len(out) >= n: break
    return out


def main():
    a = sys.argv[1:]
    n = 4
    if "--n" in a:
        i = a.index("--n"); n = int(a[i + 1]); del a[i:i + 2]
    root = a[0]
    os.makedirs(f"{root}/raw", exist_ok=True); os.makedirs(f"{root}/cut", exist_ok=True)
    from rembg import remove, new_session
    sess = new_session("isnet-general-use")
    for spec in a[1:]:
        key, term = spec.split("=", 1)
        try:
            urls = search(term, n)
        except Exception as e:
            print("busca falhou", key, e); continue
        for i, u in enumerate(urls):
            try:
                im = Image.open(io.BytesIO(requests.get(u, headers=UA, timeout=60).content)).convert("RGB")
                im.thumbnail((1400, 1400))
                im.save(f"{root}/raw/{key}_{i}.jpg", quality=92)
                cut = remove(im, session=sess); cut = cut.crop(cut.getbbox())
                cut.save(f"{root}/cut/{key}_{i}.png"); print("ok", key, i)
            except Exception as e:
                print("falhou", key, i, e)
            time.sleep(.3)


if __name__ == "__main__":
    main()
