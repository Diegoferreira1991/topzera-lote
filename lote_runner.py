# LOTE NOTURNO TOPZERA - roda NO KAGGLE (gerado a partir de lote_kernel_modelo.py pelo lote_kaggle.py).
# Uma vaga na fila = todos os robos, um depois do outro. Nenhum robo posta: cada um grava o pacote
# (CANAL | CONTA | MOTOR) em /kaggle/working/lote/<motor>/ e o PC posta depois (postar_lote.py).
import glob, json, os, re, shutil, subprocess, sys, time, zipfile

# 08/12/2026: o mesmo script roda no GitHub Actions (plano B). La os valores vem por variavel de ambiente.
RUN_ID = os.environ.get("LOTE_RUN_ID") or "__RUN_ID__"
W = os.environ.get("LOTE_W") or "/kaggle/working"
INPUT = os.environ.get("LOTE_INPUT") or "/kaggle/input"
CODE = "/tmp/topf"
CFG = "/tmp/topf_cfg"
SUDO = "" if os.geteuid() == 0 else "sudo "
NO_GITHUB = bool(os.environ.get("GITHUB_ACTIONS"))
SESSAO_S = float(os.environ.get("LOTE_SESSAO_H") or 11) * 3600
T0 = time.time()
os.makedirs(W + "/logs", exist_ok=True)
LOG = open(W + "/logs/_lote.txt", "w", encoding="utf-8")
SEGREDOS = []


def log(*a):
    s = " ".join(str(x) for x in a)
    for v in SEGREDOS:
        s = s.replace(v, "***")
    print(s, flush=True)
    LOG.write(s + "\n")
    LOG.flush()


def sh(cmd, t=600, cwd=None, env=None):
    try:
        p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=t, cwd=cwd, env=env)
        return (p.stdout + p.stderr).strip()
    except Exception as e:
        return "ERRO: " + type(e).__name__


def achar(nome):
    for raiz, _, files in os.walk(INPUT):
        if nome in files:
            return os.path.join(raiz, nome)
    return None


log("RUN_ID", RUN_ID)
# ---------------------------------------------------------------- 1. codigo, assets e estado
shutil.rmtree(CODE, ignore_errors=True)
os.makedirs(CODE)
def raiz_com(marca):
    """O Kaggle DESCOMPACTA zip enviado em dataset: o pacote chega como pasta. Acha a raiz pela marca."""
    for raiz, dirs, files in os.walk(INPUT):
        if marca in files or marca in dirs:
            return raiz
    return None


# (zip, marca que so existe na raiz daquele pacote, obrigatorio)
for z, marca, obrig in (("topf_code.zip", "lote.py", True), ("topf_assets.pacote", "musicas_academy", False), ("topf_estado.zip", "lote.json", True)):
    arq = achar(z) or achar(z.replace(".pacote", ".zip"))   # .pacote = zip que o Kaggle nao descompacta (acervo grande)
    if arq:
        zipfile.ZipFile(arq).extractall(CODE)
        log("extraido", z)
        continue
    r = raiz_com(marca)
    if r:
        shutil.copytree(r, CODE, dirs_exist_ok=True, copy_function=shutil.copyfile)
        log("copiado (o Kaggle ja tinha descompactado)", z, "de", r)
        continue
    log("FALTA", z, "nos datasets" + (" - parando" if obrig else " (segue sem)"), "| conteudo:", sh(f"ls -R {INPUT} | head -30"))
    if obrig:
        sys.exit(1)
sh("chmod -R u+rwX " + CODE)
# TRAVA: o codigo que chegou e EXATAMENTE o que o PC mandou? Senao para (nada de video com codigo velho)
ESPERADA = os.environ.get("LOTE_VERSAO") or "__VERSAO_CODIGO__"
chegou = open(CODE + "/versao_codigo.txt", encoding="utf-8").read().strip() if os.path.exists(CODE + "/versao_codigo.txt") else "(sem versao)"
if chegou != ESPERADA:
    log("CODIGO DESATUALIZADO NO KAGGLE: esperada", ESPERADA, "| chegou", chegou, "- PARANDO sem gerar nada")
    json.dump({"run_id": RUN_ID, "erro": "codigo_desatualizado", "esperada": ESPERADA, "chegou": chegou, "jobs": []},
              open(W + "/resumo.json", "w", encoding="utf-8"), ensure_ascii=False)
    sys.exit(1)
log("codigo conferido: versao", chegou)
jobs = json.load(open(CODE + "/lote.json", encoding="utf-8"))
if os.environ.get("LOTE_SO"):   # GitHub: cada robo roda numa maquina propria, ao mesmo tempo
    jobs = [j for j in jobs if j["id"] in os.environ["LOTE_SO"].split(",")]
log("trabalhos:", [j["id"] for j in jobs])

# ---------------------------------------------------------------- 2. chaves (Secret; dataset so de reserva)
txt = os.environ.get("TOPF_CONFIG") or None   # GitHub Secret
if txt:
    log("config lida do secret TOPF_CONFIG (GitHub)")
else:
    try:
        from kaggle_secrets import UserSecretsClient
        txt = UserSecretsClient().get_secret("TOPF_CONFIG")
        log("config lida do secret TOPF_CONFIG")
    except Exception as e:
        log("secret TOPF_CONFIG indisponivel (" + type(e).__name__ + ") - tentando o dataset de reserva")
if txt is None and achar("config_kaggle.json"):
    txt = open(achar("config_kaggle.json"), encoding="utf-8").read()
    log("config lida do dataset topf-config (reserva)")
if txt is None:
    log("CONFIG NAO ENCONTRADA - parando")
    sys.exit(1)
dados = json.loads(txt)
# 08/12/2026: a config do canal vem do PC a cada lote (config_sem_chaves.json no pacote de estado); do Secret
# so as chaves. GitHub e Kaggle ficam sempre com a MESMA config (a do PC na hora do envio).
if os.path.exists(CODE + "/config_sem_chaves.json"):
    atual = json.load(open(CODE + "/config_sem_chaves.json", encoding="utf-8"))
    atual["keys"] = dados.get("keys", {})
    dados = atual
    txt = json.dumps(dados, ensure_ascii=False)
    log("config do canal: a do PC de hoje (chaves do Secret)")


def coletar(o):
    if isinstance(o, dict):
        [coletar(v) for v in o.values()]
    elif isinstance(o, list):
        [coletar(v) for v in o]
    elif isinstance(o, str) and len(o) >= 8:
        SEGREDOS.append(o)


coletar(dados.get("keys", {}))
if NO_GITHUB:   # log do GitHub e publico (repositorio publico): esconde cada chave
    for v in SEGREDOS:
        print("::add-mask::" + v, flush=True)
os.makedirs(CFG + "/musicas", exist_ok=True)
open(CFG + "/config.json", "w", encoding="utf-8").write(txt)
if os.path.isdir(CODE + "/_musicas_usuario"):
    for f in glob.glob(CODE + "/_musicas_usuario/*"):
        shutil.copy(f, CFG + "/musicas/")

# ---------------------------------------------------------------- 3. ambiente (uma vez para todos os robos)
lib = "/usr/share/fonts/truetype/liberation/"
if not os.path.exists(lib + "LiberationSans-Bold.ttf"):
    sh(SUDO + "apt-get update -qq; " + SUDO + "DEBIAN_FRONTEND=noninteractive apt-get install -y -qq fonts-liberation", 600)
    lib = (glob.glob("/usr/share/fonts/truetype/liberation*/LiberationSans-Bold.ttf") or [lib + "x"])[0].rsplit("/", 1)[0] + "/"
# caminhos de fonte do Windows usados no codigo (08/12: + impact/segoe das miniaturas; tambem o nome com "\",
# que no Linux vira um arquivo so chamado "C:\Windows\Fonts\impact.ttf" na pasta atual)
_narrow = lib + "LiberationSansNarrow-Bold.ttf"
FONTES_WIN = (("LiberationSans-Bold.ttf", "arialbd.ttf"), ("LiberationSans-Regular.ttf", "arial.ttf"),
              (_narrow if os.path.exists(_narrow) else lib + "LiberationSans-Bold.ttf", "impact.ttf"),
              ("LiberationSans-Regular.ttf", "segoeui.ttf"), ("LiberationSans-Bold.ttf", "segoeuib.ttf"),
              ("LiberationSans-Bold.ttf", "seguibl.ttf"))
for pasta in (CODE, CODE + "/academy", CODE + "/topexplica"):
    os.makedirs(pasta + "/C:/Windows/Fonts", exist_ok=True)
    for a, b in FONTES_WIN:
        origem = a if a.startswith("/") else lib + a
        shutil.copy(origem, pasta + "/C:/Windows/Fonts/" + b)
        shutil.copy(origem, pasta + "/C:\\Windows\\Fonts\\" + b)
d = "/usr/share/fonts/truetype/arialcompat"
sh(SUDO + "mkdir -p " + d)
for a, b in FONTES_WIN:
    sh(SUDO + "cp '" + (a if a.startswith("/") else lib + a) + "' " + d + "/" + b)
sh(SUDO + "fc-cache -f")
t = time.time()
log("npm ci:", sh("npm ci --no-audit --no-fund 2>&1 | tail -2", 900, CODE), "|", round(time.time() - t), "s")
log("hyperframes:", os.path.exists(CODE + "/node_modules/.bin/hyperframes"))
APT = ("libnss3 libnspr4 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 libatspi2.0-0 libxcomposite1 "
       "libxdamage1 libxfixes3 libxrandr2 libgbm1 libpango-1.0-0 libcairo2 libasound2t64")
if NO_GITHUB:
    APT += " ffmpeg"
sh(SUDO + "apt-get update -qq 2>&1 | tail -1", 300)
if "E: " in sh(SUDO + "DEBIAN_FRONTEND=noninteractive apt-get install -y -qq " + APT + " 2>&1 | tail -3", 900):
    for pkg in APT.split():
        sh(SUDO + "DEBIAN_FRONTEND=noninteractive apt-get install -y -qq " + pkg, 300)
if NO_GITHUB:   # o Kaggle ja vem com isso; a maquina do GitHub nao (torch so CPU: bem menor)
    log("pip torch cpu:", sh("pip install -q torch --index-url https://download.pytorch.org/whl/cpu 2>&1 | tail -1", 1200))
    log("pip base:", sh("pip install -q pillow numpy requests edge-tts flask google-api-python-client google-auth "
                        "google-auth-oauthlib psutil opencv-python-headless transformers rembg onnxruntime 2>&1 | tail -1", 1200))
log("pip playwright:", sh("pip install -q playwright 2>&1 | tail -1", 600))
log("chromium do playwright:", sh("python -m playwright install chromium 2>&1 | tail -1", 900) or "ok")

ENV = {**os.environ, "TOPFINANCAS_CONFIG_DIR": CFG, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
       "HF_WORKERS": "4", "HF_QUALITY": "delivery", "HF_LOW_MEMORY": "0", "FOTO3D": "1", "FOTO3D_MAX": "10",
       "LOTE_SAIDA": W + "/lote", "LOTE_LADO": "github" if NO_GITHUB else "kaggle"}
MAPA = {"cv2": "opencv-python-headless", "PIL": "pillow", "googleapiclient": "google-api-python-client",
        "google_auth_oauthlib": "google-auth-oauthlib", "piper": "piper-tts", "yaml": "pyyaml", "bs4": "beautifulsoup4",
        "dotenv": "python-dotenv", "skimage": "scikit-image", "sklearn": "scikit-learn", "edge_tts": "edge-tts"}
for cwd, imp in ((".", "import app, config_usuario, lote, foto3d, enquadrar, figurinhas"), ("academy", "import app"),
                 ("topexplica", "import novo")):
    for _ in range(12):
        out = sh(f"python -c '{imp}' 2>&1 | tail -12 && echo IMPORT_OK", 240, os.path.join(CODE, cwd), {**ENV, "LOTE_SAIDA": "/tmp/lote_import"})
        if "IMPORT_OK" in out and "Error" not in out:
            log("import ok:", cwd)
            break
        m = re.search(r"No module named '([\w\.]+)'", out)
        if not m:
            log("IMPORT FALHOU em", cwd, ":\n" + out[-800:])
            break
        mod = m.group(1).split(".")[0]
        log("instalando", MAPA.get(mod, mod.replace("_", "-")), sh("pip install -q " + MAPA.get(mod, mod.replace("_", "-")) + " 2>&1 | tail -1", 600))
log("== AMBIENTE PRONTO em", round(time.time() - T0), "s ==")

# ---------------------------------------------------------------- 4. os robos, um depois do outro
resumo = []
for j in jobs:
    if time.time() - T0 > SESSAO_S - j.get("timeout", 7200):
        resumo.append({"id": j["id"], "status": "pulado", "motivo": "sem tempo na sessao"})
        log("PULADO (sem tempo):", j["id"])
        continue
    log("== ROBO", j["id"], "==", j.get("canal", ""))
    t = time.time()
    antes = set(glob.glob(W + "/lote/*/manifesto.json"))
    with open(W + "/logs/" + j["id"] + ".log", "w", encoding="utf-8") as f:
        try:
            p = subprocess.run([sys.executable, "-u"] + j["cmd"], cwd=os.path.join(CODE, j.get("cwd", ".")), env=ENV,
                               stdout=f, stderr=subprocess.STDOUT, timeout=j.get("timeout", 7200))
            rc = p.returncode
        except subprocess.TimeoutExpired:
            rc = "tempo esgotado"
    novos = sorted(set(glob.glob(W + "/lote/*/manifesto.json")) - antes)
    status = "ok" if novos else "falhou"
    resumo.append({"id": j["id"], "canal": j.get("canal", ""), "status": status, "codigo": rc,
                   "pacotes": [os.path.basename(os.path.dirname(x)) for x in novos], "segundos": round(time.time() - t)})
    log("  ->", status, "| codigo", rc, "| pacotes", resumo[-1]["pacotes"], "|", resumo[-1]["segundos"], "s")
    # 08/12: o TopExplica escreve o detalhe (novo.py, miniatura, Reel) em videos/robo_diario.log - traz junto
    if j["id"] == "topexplica" and os.path.exists(CODE + "/topexplica/videos/robo_diario.log"):
        shutil.copy(CODE + "/topexplica/videos/robo_diario.log", W + "/logs/topexplica_detalhe.log")
    # mascara chaves nos logs do robo
    for caminho in glob.glob(W + "/logs/" + j["id"] + "*.log"):
        txt_log = open(caminho, encoding="utf-8", errors="replace").read()
        for v in SEGREDOS:
            txt_log = txt_log.replace(v, "***")
        open(caminho, "w", encoding="utf-8").write(txt_log)

# estado depois (historicos e temas como o Kaggle deixou) - so para conferencia; quem decide e o PC
with zipfile.ZipFile(W + "/estado_depois.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for rel in json.load(open(CODE + "/estado_arquivos.json", encoding="utf-8")):
        if os.path.exists(os.path.join(CODE, rel)):
            z.write(os.path.join(CODE, rel), rel)
json.dump({"run_id": RUN_ID, "jobs": resumo, "segundos": round(time.time() - T0)}, open(W + "/resumo.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
log("== LOTE TERMINADO em", round(time.time() - T0), "s ==", [(r["id"], r["status"]) for r in resumo])
