#!/bin/sh
cd "$(dirname "$0")"
echo "Iniciando o Sistema da Pizzaria..."
echo "Abra no navegador: http://localhost:8765"
exec python3 servidor.py
