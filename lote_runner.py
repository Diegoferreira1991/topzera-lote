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

# 09/12/2026 (Diego: "GitHub e Kaggle IDENTICOS, para produzir exatamente videos iguais do mesmo nivel"):
# ferramentas com VERSAO FIXA, as mesmas do PC (onde os testes sao feitos), baixadas igual nos 2 lados.
# Antes: cada maquina usava o Node/ffmpeg/bibliotecas que tinha (Kaggle != GitHub). Mudou no PC? muda AQUI.
NODE_V, FFMPEG_V, TORCH_V = "24.19.0", "8.1", "2.5.1"
PINS = ["pillow==12.1.1", "numpy==2.3.5", "opencv-python-headless==4.11.0.86", "requests==2.32.5", "playwright==1.58.0",
        "rembg==2.0.85", "onnxruntime==1.31.0", "transformers==4.45.0", "edge-tts==7.3.0", "flask==3.1.2",
        "google-api-python-client==2.193.0", "google-auth==2.63.1", "google-auth-oauthlib==1.3.0", "psutil==7.2.2",
        "scikit-image==0.26.0", "scipy==1.17.1", "beautifulsoup4==4.14.3", "pyyaml==6.0.3", "python-dotenv==1.2.1",
        "imageio==2.37.3", "matplotlib==3.11.2"]
FER = "/tmp/ferramentas"
os.makedirs(FER, exist_ok=True)
log("node fixo:", sh(f"curl -sL https://nodejs.org/dist/v{NODE_V}/node-v{NODE_V}-linux-x64.tar.xz | tar -xJ -C {FER} && echo ok", 900))
log("ffmpeg fixo:", sh(f"curl -sL https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-n{FFMPEG_V}-latest-linux64-gpl-{FFMPEG_V}.tar.xz"
                       f" | tar -xJ -C {FER} && echo ok", 900))
os.environ["PATH"] = (f"{FER}/node-v{NODE_V}-linux-x64/bin:{FER}/ffmpeg-n{FFMPEG_V}-latest-linux64-gpl-{FFMPEG_V}/bin:"
                      + os.environ.get("PATH", ""))
log("pip torch fixo:", sh(f"pip install -q torch=={TORCH_V} --index-url https://download.pytorch.org/whl/cpu 2>&1 | tail -1", 1800))
# 28/12/2026 (Top Space, Voyager: "profundidade falhou" em TODAS as fotos no Kaggle): o Kaggle ja vem com o torchvision 0.26 (feito
# para o torch 2.11); com o torch fixo 2.5.1 acima ele quebra ("operator torchvision::nms does not exist") e a IA de profundidade
# (transformers) nao abre. O par 0.20.1 nao existe para o Python do Kaggle (testado). O GitHub funciona SEM torchvision, entao:
# so onde ele esta INSTALADO e quebrado, sai (ninguem do motor usa torchvision). Onde funciona ou nao existe, nada muda.
if sh("python -c \"import torchvision\" >/dev/null 2>&1; r=$?; pip show torchvision >/dev/null 2>&1 && [ $r -ne 0 ] && echo QUEBRADO", 300).strip() == "QUEBRADO":
    log("torchvision quebrado (nao combina com o torch fixo), removido:", sh("pip uninstall -y torchvision 2>&1 | tail -1", 600),
        "| profundidade abre:", sh("python -c \"from transformers import pipeline; print('sim')\" 2>&1 | tail -1", 600)[-120:])
_out = sh("pip install -q " + " ".join(PINS) + " 2>&1 | tail -3", 1800)
if "ERROR" in _out:   # uma versao nao existe para este Python: instala uma a uma e a ficha mostra a diferenca
    log("pip fixo com erro, instalando uma a uma:", _out[-300:])
    for _p in PINS:
        if "ERROR" in sh("pip install -q " + _p + " 2>&1 | tail -1", 900):
            log("  VERSAO FIXA INDISPONIVEL:", _p, "->", sh("pip install -q " + _p.split("==")[0] + " 2>&1 | tail -1", 900) or "instalada a atual")
else:
    log("pip fixo: ok")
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
# (09/12/2026: torch, pillow, numpy, playwright... agora com versao fixa nos 2 lados - ver PINS acima)
log("chromium do playwright:", sh("python -m playwright install chromium 2>&1 | tail -1", 900) or "ok")

ENV = {**os.environ, "TOPFINANCAS_CONFIG_DIR": CFG, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
       "HF_WORKERS": "4", "HF_QUALITY": "delivery", "HF_LOW_MEMORY": "0", "FOTO3D": "1", "FOTO3D_MAX": "10",
       "LOTE_SAIDA": W + "/lote", "LOTE_LADO": "github" if NO_GITHUB else "kaggle"}
MAPA = {"cv2": "opencv-python-headless", "PIL": "pillow", "googleapiclient": "google-api-python-client",
        "google_auth_oauthlib": "google-auth-oauthlib", "piper": "piper-tts", "yaml": "pyyaml", "bs4": "beautifulsoup4",
        "dotenv": "python-dotenv", "skimage": "scikit-image", "sklearn": "scikit-learn", "edge_tts": "edge-tts"}
for cwd, imp in ((".", "import app, config_usuario, lote, foto3d, enquadrar, figurinhas"), ("academy", "import app")):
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

# 09/12/2026: FICHA DO AMBIENTE - o que esta maquina usou de fato. O PC compara a do GitHub com a do Kaggle a cada
# lote (sincronizar.py) e avisa qualquer diferenca: os 2 lados tem que fazer o MESMO video, do mesmo nivel.
import hashlib, importlib.metadata as _md
_ficha = {"lado": "github" if NO_GITHUB else "kaggle", "python": sys.version.split()[0],
          "sistema": sh(". /etc/os-release && echo $PRETTY_NAME"),
          "node": sh("node --version"), "ffmpeg": sh("ffmpeg -version | head -1").split(" Copyright")[0],
          "hyperframes": sh("node -e \"console.log(require('./node_modules/hyperframes/package.json').version)\"", 60, CODE),
          "chromium": sh("python -c \"from playwright.sync_api import sync_playwright as s; p=s().start(); b=p.chromium.launch(); "
                         "print('CHROMIUM='+b.version); b.close(); p.stop()\" 2>&1 | grep -o 'CHROMIUM=.*' | cut -d= -f2", 180) or 'NAO INSTALOU',
          "pacotes": {}, "fontes": {}}
for _p in ["torch"] + [x.split("==")[0] for x in PINS]:
    try:
        _ficha["pacotes"][_p] = _md.version(_p).split("+")[0]
    except Exception:
        _ficha["pacotes"][_p] = "-"
for _f in sorted(glob.glob(CODE + "/fontes/*")) + ["/usr/share/fonts/truetype/arialcompat/" + b for _, b in FONTES_WIN]:
    if os.path.isfile(_f):
        _ficha["fontes"][os.path.basename(_f)] = hashlib.md5(open(_f, "rb").read()).hexdigest()[:10]
json.dump(_ficha, open(W + "/ambiente.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log("FICHA DO AMBIENTE:", json.dumps({k: v for k, v in _ficha.items() if k != "fontes"}, ensure_ascii=False))

# ---------------------------------------------------------------- 4. os robos, um depois do outro
resumo = []
TENTATIVAS = 3                # 18/12/2026 (Diego): falhou? tenta de novo AQUI, com o roteiro e a voz que ja ficaram bons. Antes o dia era perdido
TEMPO_MIN = 40 * 60           # menos que isso nao da para montar de novo


def fora_do_texto(reg):
    """Motivo da falha nao foi o texto nem a voz? So entao vale reaproveitar os dois."""
    ult = [l for l in reg.splitlines() if re.search(r"parado antes de montar|Exception|Error\b|Parado|TRAVA|ERRO ao gerar", l)][-3:]
    return not re.search(r"narra[cç][aã]o|\bvoz\b|legenda|sem fala|roteiro|pouc[ao]s palavras|com so \d+ palavras|texto da narra", " ".join(ult), re.I)


def guardar_estado():
    """Historicos como chegaram do PC: a tentativa que falhou nao pode marcar o tema como usado."""
    return {rel: open(os.path.join(CODE, rel), "rb").read() for rel in json.load(open(CODE + "/estado_arquivos.json", encoding="utf-8"))
            if os.path.isfile(os.path.join(CODE, rel))}


def devolver_estado(guardado):
    for rel, dados_ in guardado.items():
        open(os.path.join(CODE, rel), "wb").write(dados_)


def assistir(manifestos, arq_log):
    """18/12/2026: revisor_final.py assiste ao video pronto. True = defeito grave. Se o revisor quebrar, o video segue."""
    grave = False
    for x in manifestos:
        with open(arq_log, "a", encoding="utf-8") as f:
            try:
                # 27/12/2026: o revisor do video do Top Space usava as chaves dos OUTROS canais (~180 pedidos): ele roda fora do robo.py,
                # sem a trava. Video do Top Space = so as chaves do Top Space (config_usuario.chaves)
                env = {**ENV, "TOPZERA_CANAL": "topspace"} if os.path.basename(os.path.dirname(x)) == "topspace" else ENV
                grave |= subprocess.run([sys.executable, "-u", "revisor_final.py", os.path.dirname(x)], cwd=CODE, env=env, stdout=f, stderr=subprocess.STDOUT, timeout=1200).returncode == 3
            except Exception as e:
                f.write(f"[ANOTADO] o revisor final nao rodou ({type(e).__name__})\n")
    return grave


for j in jobs:
    if time.time() - T0 > SESSAO_S - j.get("timeout", 7200):
        resumo.append({"id": j["id"], "status": "pulado", "motivo": "sem tempo na sessao"})
        log("PULADO (sem tempo):", j["id"])
        continue
    log("== ROBO", j["id"], "==", j.get("canal", ""))
    t = time.time()
    antes = set(glob.glob(W + "/lote/*/manifesto.json"))
    arq_log, etapas_dir, estado0, vez = W + "/logs/" + j["id"] + ".log", "/tmp/etapas_" + j["id"], guardar_estado(), 0
    shutil.rmtree(etapas_dir, ignore_errors=True)
    open(arq_log, "w").close()
    while True:
        vez += 1
        sobra = SESSAO_S - (time.time() - T0)
        ini_log = os.path.getsize(arq_log)
        with open(arq_log, "a", encoding="utf-8") as f:
            f.write(f"==== tentativa {vez} de {TENTATIVAS} ====\n")
            f.flush()
            try:
                p = subprocess.run([sys.executable, "-u"] + j["cmd"], cwd=os.path.join(CODE, j.get("cwd", ".")),
                                   env={**ENV, "ETAPAS_DIR": etapas_dir, "LOTE_SEMENTE": RUN_ID + j["id"], "ULTIMA_TENTATIVA": "1" if vez == TENTATIVAS else "0"},
                                   stdout=f, stderr=subprocess.STDOUT, timeout=min(j.get("timeout", 7200), max(600, sobra)))
                rc = p.returncode
            except subprocess.TimeoutExpired:
                rc = "tempo esgotado"
        novos = sorted(set(glob.glob(W + "/lote/*/manifesto.json")) - antes)
        # 25/12/2026: o Top Space monta sempre igual (plano pronto do PC): remontar so gastava 25 min por vez. O revisor ainda anota.
        if novos and assistir(novos, arq_log) and not j.get("sem_remontar") and vez < TENTATIVAS and SESSAO_S - (time.time() - T0) >= TEMPO_MIN:
            for x in novos:   # defeito grave confirmado: monta de novo com o mesmo texto e a mesma voz
                shutil.rmtree(os.path.dirname(x), ignore_errors=True)
            devolver_estado(estado0)
            log("  tentativa", vez, ": o revisor final achou defeito grave; monto de novo")
            continue
        # rc 0 sem video = o robo decidiu nao fazer (sem pedido, sem tema); tempo esgotado nao melhora repetindo
        if novos or rc == 0 or rc == "tempo esgotado" or vez >= TENTATIVAS or SESSAO_S - (time.time() - T0) < TEMPO_MIN:
            break
        with open(arq_log, encoding="utf-8", errors="replace") as f:
            f.seek(ini_log)
            reg = f.read()
        guarda = bool(glob.glob(etapas_dir + "/voz_*.mp3")) and fora_do_texto(reg)
        if not guarda:
            shutil.rmtree(etapas_dir, ignore_errors=True)
        devolver_estado(estado0)
        log("  tentativa", vez, "falhou; tento de novo", "com o roteiro e a voz ja aprovados" if guarda else "com texto novo")
        time.sleep(30)
    status = "ok" if novos else "falhou"
    anotados = [l.split("[ANOTADO]", 1)[1].strip()[:220] for l in open(arq_log, encoding="utf-8", errors="replace") if "[ANOTADO]" in l]
    resumo.append({"id": j["id"], "canal": j.get("canal", ""), "status": status, "codigo": rc, "tentativas": vez, "anotados": anotados[-12:],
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
# 13/12/2026 (Diego: "tudo no github"): folhas para ASSISTIR o video (1 quadro por segundo) saem prontas daqui, num pacote pequeno a parte
CONF = os.environ.get("LOTE_CONF")
if CONF:
    os.makedirs(CONF, exist_ok=True)
    for man in glob.glob(W + "/lote/*/manifesto.json"):
        pasta, motor = os.path.dirname(man), os.path.basename(os.path.dirname(man))
        shutil.copy(man, f"{CONF}/{motor}_manifesto.json")
        for im in glob.glob(pasta + "/*.jpg"):
            shutil.copy(im, f"{CONF}/{motor}_{os.path.basename(im)}")
        for v in glob.glob(pasta + "/*.mp4"):
            nome = f"{CONF}/{motor}_{os.path.basename(v)[:-4]}"
            grade = "scale=336:-1,tile=6x8" if "horizontal" in v else "scale=220:-1,tile=10x4"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", v, "-vf", "fps=1," + grade, "-q:v", "3", nome + "_%02d.jpg"])
            r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", v, "-af", "volumedetect,silencedetect=n=-45dB:d=1.5", "-vn", "-f", "null", "-"], capture_output=True, text=True)
            open(nome + "_som.txt", "w").write("\n".join(x for x in r.stderr.splitlines() if "volume" in x or "Duration" in x or "silence" in x))
    for lg in glob.glob(W + "/logs/*.log"):
        shutil.copy(lg, CONF)
json.dump({"run_id": RUN_ID, "jobs": resumo, "segundos": round(time.time() - T0)}, open(W + "/resumo.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
log("== LOTE TERMINADO em", round(time.time() - T0), "s ==", [(r["id"], r["status"]) for r in resumo])
