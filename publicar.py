#!/usr/bin/env python3
"""
Publica no Instagram os posts agendados na pasta posts/.

Cada post é uma pasta com o nome:  AAAA-MM-DD_HH-MM_tipo[_descricao]
  tipo = post   -> 1 foto/vídeo, ou várias = carrossel (até 10)
  tipo = story  -> cada arquivo vira um story, na ordem do nome
  tipo = reels  -> 1 vídeo
Dentro dela: as imagens (.jpg) / vídeos (.mp4/.mov) e, opcional, legenda.txt.
O horário é o de Brasília. O que já foi publicado fica em publicados.json.
"""
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

import requests

RAIZ = Path(__file__).resolve().parent
PASTA_POSTS = RAIZ / "posts"
REGISTRO = RAIZ / "publicados.json"
FUSO = ZoneInfo("America/Sao_Paulo")

VERSAO = os.environ.get("IG_API_VERSION", "v25.0")
API_IG = "https://graph.instagram.com/" + VERSAO   # token do "login do Instagram"
API_FB = "https://graph.facebook.com/" + VERSAO    # token do "login unificado" (usuário do sistema)
API = API_IG
TOKEN = os.environ.get("IG_TOKEN", "").strip()
MAX_POR_RODADA = int(os.environ.get("MAX_POR_RODADA", "5"))
TESTE = os.environ.get("MODO_TESTE", "false").strip().lower() == "true"

IMAGENS = {".jpg", ".jpeg"}
VIDEOS = {".mp4", ".mov"}
NOME = re.compile(r"^(\d{4})-(\d{2})-(\d{2})_(\d{2})-(\d{2})_(post|story|reels)(?:_.*)?$")


class Erro(Exception):
    pass


class AindaNaoNoAr(Exception):
    """As mídias ainda não apareceram no GitHub Pages; tenta na próxima rodada."""


def base_das_midias():
    base = os.environ.get("MEDIA_BASE_URL", "").strip().rstrip("/")
    if base:
        return base
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if "/" not in repo:
        raise Erro("Defina MEDIA_BASE_URL ou rode dentro do GitHub Actions.")
    dono, nome = repo.split("/", 1)
    if nome.lower() == f"{dono.lower()}.github.io":
        return f"https://{dono.lower()}.github.io"
    return f"https://{dono.lower()}.github.io/{nome}"


# ---------- API do Instagram ----------

def api(metodo, caminho, **campos):
    cab = {"Authorization": f"Bearer {TOKEN}"}
    url = f"{API}/{caminho}"
    try:
        if metodo == "GET":
            r = requests.get(url, params=campos, headers=cab, timeout=60)
        else:
            r = requests.post(url, data=campos, headers=cab, timeout=120)
    except requests.RequestException as e:
        raise Erro(f"Falha de conexão com o Instagram ({type(e).__name__})") from None
    try:
        dados = r.json()
    except ValueError:
        raise Erro(f"Resposta inesperada do Instagram (HTTP {r.status_code})") from None
    if r.status_code >= 400 or "error" in dados:
        e = dados.get("error", {})
        msg = e.get("error_user_msg") or e.get("message") or str(dados)
        raise Erro(f"Instagram recusou: {msg}")
    return dados


def esperar_pronto(container_id, limite_seg=600):
    inicio = time.time()
    while True:
        st = api("GET", container_id, fields="status_code,status").get("status_code")
        if st in ("FINISHED", "PUBLISHED"):
            return
        if st in ("ERROR", "EXPIRED"):
            info = api("GET", container_id, fields="status").get("status", "")
            raise Erro(f"O Instagram não conseguiu processar a mídia ({st}). {info}")
        if time.time() - inicio > limite_seg:
            raise Erro("O Instagram demorou demais para processar a mídia.")
        time.sleep(5)


def criar_e_publicar(ig_id, **campos):
    cid = api("POST", f"{ig_id}/media", **campos)["id"]
    esperar_pronto(cid)
    return api("POST", f"{ig_id}/media_publish", creation_id=cid)["id"]


# ---------- Montagem de cada post ----------

def arquivos_do_post(pasta):
    arqs = []
    for a in sorted(pasta.iterdir()):
        if a.name.startswith(".") or a.name.lower() == "legenda.txt" or a.is_dir():
            continue
        ext = a.suffix.lower()
        if ext == ".png":
            raise Erro(f"{a.name}: o Instagram só aceita JPG. Salve a imagem como .jpg.")
        if ext not in IMAGENS | VIDEOS:
            raise Erro(f"{a.name}: tipo de arquivo não aceito (use .jpg, .mp4 ou .mov).")
        arqs.append(a)
    if not arqs:
        raise Erro("Pasta sem imagem nem vídeo.")
    return arqs


def legenda_do_post(pasta):
    f = pasta / "legenda.txt"
    return f.read_text(encoding="utf-8-sig").strip() if f.exists() else ""


def url_de(base, pasta, arquivo):
    return f"{base}/posts/{quote(pasta.name)}/{quote(arquivo.name)}"


def checar_no_ar(urls):
    for u in urls:
        try:
            r = requests.head(u, allow_redirects=True, timeout=30)
        except requests.RequestException:
            raise AindaNaoNoAr(u) from None
        if r.status_code != 200:
            raise AindaNaoNoAr(u)


def eh_video(arq):
    return arq.suffix.lower() in VIDEOS


def publicar_post(ig_id, base, pasta, tipo, publicados_ids):
    arqs = arquivos_do_post(pasta)
    legenda = legenda_do_post(pasta)
    urls = [url_de(base, pasta, a) for a in arqs]

    if tipo == "reels" and (len(arqs) != 1 or not eh_video(arqs[0])):
        raise Erro("Reels precisa de exatamente 1 vídeo.")
    if tipo == "post" and len(arqs) > 10:
        raise Erro("Carrossel aceita no máximo 10 arquivos.")

    checar_no_ar(urls)

    if tipo == "story":
        for a, u in zip(arqs, urls):
            campo = "video_url" if eh_video(a) else "image_url"
            publicados_ids.append(criar_e_publicar(ig_id, media_type="STORIES", **{campo: u}))
        return

    if tipo == "reels" or (len(arqs) == 1 and eh_video(arqs[0])):
        publicados_ids.append(criar_e_publicar(
            ig_id, media_type="REELS", video_url=urls[0], caption=legenda, share_to_feed="true"))
        return

    if len(arqs) == 1:
        publicados_ids.append(criar_e_publicar(ig_id, image_url=urls[0], caption=legenda))
        return

    # carrossel
    filhos = []
    for a, u in zip(arqs, urls):
        if eh_video(a):
            cid = api("POST", f"{ig_id}/media", media_type="VIDEO", video_url=u,
                      is_carousel_item="true")["id"]
        else:
            cid = api("POST", f"{ig_id}/media", image_url=u, is_carousel_item="true")["id"]
        esperar_pronto(cid)
        filhos.append(cid)
    publicados_ids.append(criar_e_publicar(
        ig_id, media_type="CAROUSEL", children=",".join(filhos), caption=legenda))


# ---------- Principal ----------

def carregar_registro():
    if REGISTRO.exists():
        txt = REGISTRO.read_text(encoding="utf-8").strip()
        return json.loads(txt) if txt else {}
    return {}


def salvar_registro(reg):
    REGISTRO.write_text(json.dumps(reg, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                        encoding="utf-8")


def main():
    if not TOKEN:
        print("ERRO: o secret IG_TOKEN não está configurado.")
        return 1

    global API
    base = base_das_midias()
    id_fixo = os.environ.get("IG_USER_ID", "").strip()
    try:
        eu = api("GET", "me", fields="user_id,username")
        ig_id = eu.get("user_id") or eu["id"]
        usuario = eu.get("username", "?")
    except Erro as erro_ig:
        if not id_fixo:
            raise Erro(f"{erro_ig} | Se o token for do login unificado, crie a variável IG_USER_ID "
                       "com o ID da conta do Instagram.") from None
        API = API_FB
        ig_id = id_fixo
        usuario = api("GET", ig_id, fields="username").get("username", "?")
    print(f"Conta conectada: @{usuario}")
    print(f"Mídias servidas de: {base}")
    if TESTE:
        print("MODO TESTE: nada será publicado.\n")

    agora = datetime.now(FUSO)
    registro = carregar_registro()
    feitos = 0
    falhas = 0

    pastas = sorted(p for p in PASTA_POSTS.iterdir() if p.is_dir()) if PASTA_POSTS.exists() else []
    for pasta in pastas:
        m = NOME.match(pasta.name)
        if not m:
            print(f"[ignorado] {pasta.name}: nome fora do padrão AAAA-MM-DD_HH-MM_tipo")
            continue
        if pasta.name in registro:
            continue
        a, me, d, h, mi, tipo = m.groups()
        quando = datetime(int(a), int(me), int(d), int(h), int(mi), tzinfo=FUSO)

        if TESTE:
            try:
                arqs = arquivos_do_post(pasta)
                checar_no_ar([url_de(base, pasta, x) for x in arqs])
                situacao = "ok, mídias no ar"
            except AindaNaoNoAr as e:
                situacao = f"mídia ainda não está no ar: {e}"
            except Erro as e:
                situacao = f"PROBLEMA: {e}"
            marca = "vence agora" if quando <= agora else quando.strftime("agendado %d/%m %H:%M")
            print(f"[{marca}] {pasta.name} -> {situacao}")
            continue

        if quando > agora:
            continue
        if feitos >= MAX_POR_RODADA:
            print("Limite por rodada atingido; o resto sai na próxima.")
            break

        ids = []
        try:
            publicar_post(ig_id, base, pasta, tipo, ids)
            registro[pasta.name] = {"publicado_em": datetime.now(FUSO).isoformat(timespec="minutes"),
                                    "ids": ids}
            print(f"[publicado] {pasta.name}")
            feitos += 1
        except AindaNaoNoAr as e:
            print(f"[aguardando] {pasta.name}: mídia ainda não está no ar ({e}); tento na próxima rodada.")
        except Erro as e:
            registro[pasta.name] = {"erro": str(e), "em": datetime.now(FUSO).isoformat(timespec="minutes"),
                                    "ids_ja_publicados": ids}
            print(f"[ERRO] {pasta.name}: {e}")
            falhas += 1
        salvar_registro(registro)

    if not TESTE:
        print(f"\nPublicados nesta rodada: {feitos}. Erros: {falhas}.")
    return 1 if falhas else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Erro as e:
        print(f"ERRO: {e}")
        sys.exit(1)
