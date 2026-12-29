#!/usr/bin/env python3
"""
Baixa arquivos CBR/CBZ de links públicos do MediaFire presentes em um JSON.

Uso:
    python3 baixar_hqs.py arquivo.json
    python3 baixar_hqs.py arquivo.json --saida ./HQs --workers 3

Requer:
    python3 -m pip install requests beautifulsoup4 tqdm
"""

import argparse
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import unquote, urlparse

import requests
from bs4 import BeautifulSoup
from tqdm import tqdm

EXTENSOES = (".cbr", ".cbz")
TIMEOUT = (20, 120)
PADRAO_IGNORAR = re.compile(r"\b(?:álbum|album|figurinhas?)\b", re.IGNORECASE)
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def limpar_nome(valor):
    valor = re.sub(r'[\\/:*?"<>|]+', "_", str(valor or "").strip())
    valor = re.sub(r"\s+", " ", valor)
    return valor.strip(" .") or "HQ_sem_nome"


def carregar_registros(caminho):
    with open(caminho, "r", encoding="utf-8-sig") as arquivo:
        dados = json.load(arquivo)

    if isinstance(dados, list):
        return dados
    if isinstance(dados, dict):
        # Aceita tanto um objeto único quanto JSON com uma lista dentro dele.
        for chave in ("hqs", "items", "resultados", "dados"):
            if isinstance(dados.get(chave), list):
                return dados[chave]
        return [dados]

    raise ValueError("O JSON precisa conter uma lista de HQs ou um objeto.")


def deve_ignorar_registro(registro):
    campos = (
        registro.get("nome", ""),
        registro.get("tipo", ""),
        registro.get("categoria", ""),
    )
    texto = " ".join(str(valor) for valor in campos if valor is not None)
    return bool(PADRAO_IGNORAR.search(texto))


def obter_links_mediafire(registro):
    links = registro.get("links_download", [])
    if isinstance(links, str):
        links = [links]

    resultado = []
    for link in links:
        if not isinstance(link, str):
            continue
        if "mediafire.com" not in link.lower():
            continue
        if not link.lower().split("?", 1)[0].endswith(EXTENSOES + ("/file",)):
            # Links do MediaFire normalmente terminam em /file; a extensão
            # também pode estar codificada no nome do arquivo.
            if "/file/" not in link.lower() and "/file" not in link.lower():
                continue
        resultado.append(link)

    return resultado


def resolver_link_mediafire(url, sessao):
    resposta = sessao.get(url, timeout=TIMEOUT)
    resposta.raise_for_status()

    soup = BeautifulSoup(resposta.text, "html.parser")

    # O MediaFire normalmente disponibiliza o endereço real neste botão.
    botao = soup.select_one("#downloadButton")
    if botao:
        destino = botao.get("href")
        if destino and destino.startswith(("http://", "https://")):
            return destino

    # Alternativa para variações de HTML que exponham o link de download.
    for tag in soup.find_all(["a", "button"]):
        destino = tag.get("href") or tag.get("data-href")
        texto = " ".join([
            str(tag.get_text(" ", strip=True)),
            str(tag.get("id", "")),
            str(tag.get("class", "")),
        ]).lower()
        if destino and destino.startswith(("http://", "https://")):
            if "download" in texto:
                return destino

    raise RuntimeError(
        "Não foi possível encontrar o botão de download. "
        "O link pode exigir login, CAPTCHA ou estar indisponível."
    )


def nome_arquivo_da_url(url):
    nome = unquote(Path(urlparse(url).path).name)
    return limpar_nome(nome) if nome else "arquivo"


def baixar_arquivo(url, destino, sessao):
    temporario = destino.with_suffix(destino.suffix + ".part")

    with sessao.get(url, stream=True, timeout=TIMEOUT, allow_redirects=True) as resposta:
        resposta.raise_for_status()

        tipo = resposta.headers.get("Content-Type", "").lower()
        if "text/html" in tipo:
            raise RuntimeError("O servidor retornou uma página HTML em vez do arquivo.")

        tamanho = int(resposta.headers.get("Content-Length", 0))
        with open(temporario, "wb") as arquivo:
            for bloco in resposta.iter_content(chunk_size=1024 * 1024):
                if bloco:
                    arquivo.write(bloco)

    if not temporario.exists() or temporario.stat().st_size == 0:
        temporario.unlink(missing_ok=True)
        raise RuntimeError("O arquivo baixado está vazio.")

    if tamanho and temporario.stat().st_size < tamanho:
        raise RuntimeError("Download incompleto: tamanho recebido menor que o informado.")

    temporario.replace(destino)


def processar_hq(registro, pasta_saida):
    nome = limpar_nome(registro.get("nome", "HQ_sem_nome"))
    editora = limpar_nome(registro.get("editora", "Sem editora"))
    saga = limpar_nome(registro.get("saga", "Avulsas"))
    pasta = pasta_saida / editora / saga
    pasta.mkdir(parents=True, exist_ok=True)

    links = obter_links_mediafire(registro)
    if not links:
        return (nome, "IGNORADO", "Nenhum link MediaFire de arquivo encontrado.")

    resultados = []
    sessao = requests.Session()
    sessao.headers.update({"User-Agent": USER_AGENT})

    for indice, link in enumerate(links, start=1):
        extensao = Path(unquote(urlparse(link).path)).suffix.lower()
        if extensao not in EXTENSOES:
            # Em URLs terminadas em /file, tenta obter a extensão pelo nome.
            trecho = unquote(urlparse(link).path).lower()
            extensao = next((ext for ext in EXTENSOES if ext in trecho), ".cbz")

        sufixo = f" ({indice})" if len(links) > 1 else ""
        destino = pasta / f"{nome}{sufixo}{extensao}"

        if destino.exists() and destino.stat().st_size > 0:
            resultados.append(f"já existe: {destino.name}")
            continue

        try:
            url_direta = resolver_link_mediafire(link, sessao)
            baixar_arquivo(url_direta, destino, sessao)
            resultados.append(f"baixado: {destino.name}")
        except Exception as erro:
            resultados.append(f"ERRO em {link}: {erro}")
        time.sleep(0.3)

    sessao.close()
    falhas = [r for r in resultados if r.startswith("ERRO")]
    status = "ERRO" if falhas else "OK"
    return (nome, status, " | ".join(resultados))


def main():
    parser = argparse.ArgumentParser(
        description="Baixa arquivos CBR/CBZ de links públicos do MediaFire no JSON."
    )
    parser.add_argument("json", help="Caminho do arquivo JSON")
    parser.add_argument("--saida", default="downloads_hqs", help="Pasta de destino")
    parser.add_argument("--workers", type=int, default=3, help="Downloads simultâneos (1 a 5)")
    parser.add_argument("--limite", type=int, default=50, help="Máximo de HQs tentadas nesta execução")
    parser.add_argument(
        "--pendentes",
        default=None,
        help="JSON de saída com HQs não concluídas (padrão: <arquivo>_pendentes.json)",
    )
    args = parser.parse_args()

    if not 1 <= args.workers <= 5:
        parser.error("--workers precisa estar entre 1 e 5.")
    if args.limite < 1:
        parser.error("--limite precisa ser maior que zero.")

    caminho_json = Path(args.json).expanduser()
    caminho_pendentes = (
        Path(args.pendentes).expanduser()
        if args.pendentes
        else caminho_json.with_name(f"{caminho_json.stem}_pendentes.json")
    )
    pasta_saida = Path(args.saida).expanduser()
    pasta_saida.mkdir(parents=True, exist_ok=True)

    try:
        registros = carregar_registros(caminho_json)
    except Exception as erro:
        print(f"Não foi possível ler o JSON: {erro}", file=sys.stderr)
        return 1

    registros_validos = [registro for registro in registros if isinstance(registro, dict)]
    ignoradas = [registro for registro in registros_validos if deve_ignorar_registro(registro)]
    tarefas = [registro for registro in registros_validos if not deve_ignorar_registro(registro)]

    if not tarefas:
        print("Nenhum registro de HQ foi encontrado no JSON.")
        return 1

    lote = tarefas[:args.limite]
    restantes_fora_lote = tarefas[args.limite:]

    log_path = pasta_saida / "relatorio_downloads.txt"
    print(f"Registros no JSON: {len(registros_validos)}")
    print(f"Ignoradas (álbuns/figurinhas): {len(ignoradas)}")
    print(f"HQs elegíveis: {len(tarefas)}")
    print(f"HQs neste lote: {len(lote)} (limite: {args.limite})")
    print(f"Destino: {pasta_saida.resolve()}")
    print(f"Downloads simultâneos: {args.workers}")
    print(f"Próximo JSON: {caminho_pendentes.resolve()}")
    print("Iniciando... (CAPTCHA/login não são contornados pelo script)")

    resultados_por_indice = {}
    concluidas = set()

    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futuros = {
            executor.submit(processar_hq, registro, pasta_saida): (indice, registro)
            for indice, registro in enumerate(lote)
        }
        for futuro in tqdm(as_completed(futuros), total=len(futuros), desc="HQs"):
            indice, registro = futuros[futuro]
            try:
                resultado = futuro.result()
            except Exception as erro:
                resultado = (
                    registro.get("nome", "HQ_sem_nome"),
                    "ERRO",
                    str(erro),
                )

            resultados_por_indice[indice] = resultado
            if resultado[1] == "OK":
                concluidas.add(indice)

    resultados = [resultados_por_indice[i] for i in sorted(resultados_por_indice)]

    # Mantém no JSON seguinte tudo que falhou, foi ignorado ou ainda não entrou no lote.
    pendentes = [
        registro
        for indice, registro in enumerate(lote)
        if indice not in concluidas
    ] + restantes_fora_lote

    caminho_pendentes.parent.mkdir(parents=True, exist_ok=True)
    temporario_json = caminho_pendentes.with_suffix(caminho_pendentes.suffix + ".tmp")
    with open(temporario_json, "w", encoding="utf-8") as arquivo:
        json.dump(pendentes, arquivo, ensure_ascii=False, indent=2)
        arquivo.write("\n")
    temporario_json.replace(caminho_pendentes)

    with open(log_path, "w", encoding="utf-8") as log:
        for nome, status, detalhe in resultados:
            linha = f"[{status}] {nome}: {detalhe}"
            log.write(linha + "\n")

    total_ok = sum(status == "OK" for _, status, _ in resultados)
    total_erro = sum(status == "ERRO" for _, status, _ in resultados)
    total_ignorados = sum(status == "IGNORADO" for _, status, _ in resultados)

    print("\nLote concluído.")
    print(f"OK: {total_ok} | Com erro: {total_erro} | Sem link: {total_ignorados}")
    print(f"HQs restantes no JSON: {len(pendentes)}")
    print(f"Próximo JSON: {caminho_pendentes.resolve()}")
    print(f"Relatório: {log_path.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())