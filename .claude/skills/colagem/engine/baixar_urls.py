"""uso: python -I baixar_urls.py <pasta> urls.txt [--cut prefixo1,prefixo2]
urls.txt: linhas "chave url". Baixa para raw/ e (para chaves com prefixo em --cut) recorta fundo para cut/."""
import sys, io, os, requests
from PIL import Image
root, lst = sys.argv[1], sys.argv[2]
cutp = sys.argv[sys.argv.index("--cut") + 1].split(",") if "--cut" in sys.argv else None
os.makedirs(f"{root}/raw", exist_ok=True); os.makedirs(f"{root}/cut", exist_ok=True)
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"}
sess = None
for line in open(lst, encoding="utf8"):
    if not line.strip(): continue
    k, u = line.split(None, 1); u = u.strip()
    try:
        im = Image.open(io.BytesIO(requests.get(u, headers=H, timeout=40).content)).convert("RGB")
        im.save(f"{root}/raw/{k}.jpg", quality=93)
        if cutp is None or any(k.startswith(p) for p in cutp):
            if sess is None:
                from rembg import new_session; sess = new_session("isnet-general-use")
            from rembg import remove
            c = remove(im, session=sess); c.crop(c.getbbox()).save(f"{root}/cut/{k}.png")
        print("ok", k, im.size)
    except Exception as e:
        print("falhou", k, e)
