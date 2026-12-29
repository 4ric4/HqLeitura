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

