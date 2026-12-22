#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sistema de Pizzaria/Restaurante - versao minima vendavel
Backend em Python puro (biblioteca padrao) + SQLite. Sem dependencias.
Rode:  python3 servidor.py        (ou python servidor.py no Windows)
Abra:  http://localhost:8765
"""
import json, os, re, shutil, sqlite3, sys, threading
from datetime import datetime, date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

def _pasta_do_programa():
    """Pasta gravável do sistema: ao lado do .exe (PyInstaller) ou do servidor.py.
    É onde ficam dados.db e backup/ — nunca na pasta temporária do executável."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))

def _pasta_de_recursos():
    """Pasta dos arquivos embutidos (interface). No executável onefile é a
    pasta temporária _MEIPASS; rodando pelo código, é a pasta do servidor.py."""
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))

BASE = _pasta_do_programa()
PUBLIC = os.path.join(_pasta_de_recursos(), "public")
if not os.path.isdir(PUBLIC):  # segurança: interface ao lado do programa
    PUBLIC = os.path.join(BASE, "public")
DB_PATH = os.path.join(BASE, "dados.db")
BACKUP_DIR = os.path.join(BASE, "backup")
PORT = int(os.environ.get("PORT", "8765"))

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def r2(x):
    return round(float(x or 0) + 1e-9, 2)

# Trava das escritas: o servidor é multithread (celular + caixa ao mesmo
# tempo) e sem ela dois pedidos simultâneos podem repetir o número do dia
# ou travar o SQLite ("database is locked").
TRAVA_ESCRITA = threading.Lock()

def valor_numero(valor, campo, minimo=None):
    """Converte para float validando tipo/faixa; erro vira 400, não 500."""
    if isinstance(valor, bool) or valor is None or valor == "":
        raise ValueError(f"Informe um valor válido para {campo}.")
    try:
        v = float(str(valor).replace(",", "."))
    except (TypeError, ValueError):
        raise ValueError(f"Informe um valor válido para {campo}.")
    if v != v or v in (float("inf"), float("-inf")):
        raise ValueError(f"Informe um valor válido para {campo}.")
    if minimo is not None and v < minimo:
        raise ValueError(f"{campo} não pode ser menor que {minimo:g}.")
    return v

def texto(valor):
    return valor.strip() if isinstance(valor, str) else ""

def data_valida(valor, campo="data"):
    try:
        return datetime.strptime(str(valor), "%Y-%m-%d").date().isoformat()
    except (TypeError, ValueError):
        raise ValueError(f"Informe uma {campo} válida (AAAA-MM-DD).")

# ---------------------------------------------------------------- schema/seed
SCHEMA = """
CREATE TABLE IF NOT EXISTS config(chave TEXT PRIMARY KEY, valor TEXT);
CREATE TABLE IF NOT EXISTS categorias(id INTEGER PRIMARY KEY, nome TEXT NOT NULL, ordem INTEGER DEFAULT 0, ativa INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS tamanhos(id INTEGER PRIMARY KEY, nome TEXT NOT NULL, sigla TEXT NOT NULL, ordem INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS produtos(id INTEGER PRIMARY KEY, categoria_id INTEGER REFERENCES categorias(id),
  nome TEXT NOT NULL, descricao TEXT DEFAULT '', tipo TEXT DEFAULT 'item', preco REAL, ativo INTEGER DEFAULT 1, ordem INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS precos(produto_id INTEGER REFERENCES produtos(id) ON DELETE CASCADE,
  tamanho_id INTEGER REFERENCES tamanhos(id), preco REAL, PRIMARY KEY(produto_id,tamanho_id));
CREATE TABLE IF NOT EXISTS bordas(id INTEGER PRIMARY KEY, nome TEXT NOT NULL, preco REAL NOT NULL, ativa INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS clientes(id INTEGER PRIMARY KEY, nome TEXT NOT NULL, telefone TEXT DEFAULT '',
  endereco TEXT DEFAULT '', bairro TEXT DEFAULT '', referencia TEXT DEFAULT '', obs TEXT DEFAULT '',
  criado_em TEXT DEFAULT (datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS pedidos(id INTEGER PRIMARY KEY, numero INTEGER,
  tipo TEXT NOT NULL DEFAULT 'delivery', mesa TEXT DEFAULT '',
  cliente_id INTEGER REFERENCES clientes(id), cliente_nome TEXT DEFAULT '', telefone TEXT DEFAULT '',
  endereco TEXT DEFAULT '', bairro TEXT DEFAULT '', referencia TEXT DEFAULT '',
  subtotal REAL DEFAULT 0, taxa_entrega REAL DEFAULT 0, desconto REAL DEFAULT 0, total REAL DEFAULT 0,
  pagamento TEXT DEFAULT 'dinheiro', troco_para REAL DEFAULT 0,
  status TEXT DEFAULT 'recebido', obs TEXT DEFAULT '',
  criado_em TEXT DEFAULT (datetime('now','localtime')), atualizado_em TEXT DEFAULT (datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS pedido_itens(id INTEGER PRIMARY KEY, pedido_id INTEGER REFERENCES pedidos(id) ON DELETE CASCADE,
  descricao TEXT NOT NULL, qtd INTEGER DEFAULT 1, preco_unit REAL DEFAULT 0, obs TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS fechamentos(id INTEGER PRIMARY KEY, data TEXT NOT NULL, total REAL, qtd_pedidos INTEGER,
  detalhe TEXT, criado_em TEXT DEFAULT (datetime('now','localtime')));
"""

# Cardapio real da Telepizza (Anota AI, extraido em 21/12/2026)
# (numero, nome, descricao, precoP, precoM, precoG)  None = tamanho nao vendido
PIZZAS = [
 ("01","Marguerita","Molho de tomate, mussarela, tomate e manjericão",29,29,34),
 ("02","Mussarela","Molho de tomate, mussarela e orégano",29,29,34),
 ("03","Mista","Molho de tomate, mussarela, presunto e orégano",29,29,34),
 ("04","Calabresa I","Molho de tomate, mussarela, calabresa e orégano",29,29,34),
 ("05","Napolitana","Molho de tomate, mussarela, tomate, parmesão e orégano",29,29,34),
 ("06","Calabresa II","Molho de tomate, calabresa e cebola (sem mussarela)",29,29,34),
 ("07","Calabresa Acebolada","Molho de tomate, mussarela, calabresa e cebola",29,29,34),
 ("08","Milho Verde","Molho de tomate, mussarela e milho verde",29,29,34),
 ("09","Paulista","Molho de tomate, mussarela, presunto, tomate e orégano",29,29,34),
 ("10","Calamista","Molho de tomate, mussarela, calabresa e presunto",32,30,37),
 ("11","Três Queijos","Molho de tomate, mussarela, catupiry e parmesão",32,30,37),
 ("13","Do Pizzaiolo","Molho de tomate, mussarela e ingredientes do pizzaiolo",32,30,37),
 ("14","Atum","Molho de tomate, mussarela, atum e cebola",32,30,37),
 ("15","Original","Molho de tomate, mussarela e ingredientes originais da casa",32,30,37),
 ("16","Baiana","Molho de tomate, mussarela, calabresa, pimenta e cebola",34,32,39),
 ("17","Quatro Queijos","Molho de tomate, mussarela, catupiry, parmesão e gorgonzola",34,32,39),
 ("18","Crocante","Molho de tomate, mussarela e cobertura crocante",34,32,39),
 ("19","Lombinho","Molho de tomate, mussarela e lombinho",34,32,39),
 ("20","Portuguesa","Molho de tomate, mussarela, presunto, ovo, cebola, pimentão e azeitona",34,32,39),
 ("21","Bacon","Molho de tomate, mussarela e bacon",34,32,39),
 ("22","Tio Bruno","Molho de tomate, mussarela e ingredientes especiais da casa",34,32,39),
 ("23","Frango com Mussarela","Molho de tomate, mussarela e frango desfiado",34,32,39),
 ("24","Caipira","Molho de tomate, frango, milho e catupiry (sem mussarela)",34,32,39),
 ("25","Bolonhesa","Molho de tomate, mussarela e carne moída temperada",34,32,39),
 ("26","Pepperoni","Molho de tomate, mussarela e pepperoni",34,32,39),
 ("27","Quatro Estações","Quatro sabores em uma pizza (só Grande)",None,None,39),
 ("28","Quatro Estações II","Quatro sabores em uma pizza (só Grande)",None,None,39),
 ("29","À Moda","Molho de tomate, mussarela e ingredientes à moda da casa",35,33,41),
 ("30","Americana","Molho de tomate, mussarela, presunto, bacon e ovo",35,30,41),
 ("31","Carne de Sol","Molho de tomate, mussarela e carne de sol desfiada",35,33,41),
 ("32","Frango Catupiry","Molho de tomate, mussarela, frango desfiado e catupiry",35,33,41),
 ("33","Camarão","Molho de tomate, mussarela e camarão",40,38,45),
 ("35","Prestígio","Chocolate e coco ralado",24,29,36),
 ("36","Beijinho","Leite condensado e coco ralado",24,29,36),
 ("37","Brigadeiro","Chocolate e granulado",24,29,36),
 ("38","M&M","Chocolate e M&M",30,35,40),
 ("39","Goiabada","Mussarela e goiabada",24,29,36),
 ("40","Dois Amores","Chocolate ao leite e chocolate branco",25,30,37),
 ("41","Nordestina","Molho de tomate, mussarela, carne de sol e queijo coalho",32,37,44),
 ("44","Mussarela Doce","Mussarela com toque doce",30,35,40),
 ("45","Paçoquita","Doce de amendoim e paçoquita",30,35,40),
 ("46","Do Patrão","Ingredientes especiais escolhidos pelo patrão",32,37,44),
 ("47","Queijo c/ Fritas","Molho de tomate, mussarela e batata frita",32,37,44),
 ("48","Calabresa c/ Fritas","Molho de tomate, mussarela, calabresa e batata frita",32,37,44),
 ("49","Bis","Chocolate e Bis",30,35,40),
 ("54","KitKat","Chocolate e KitKat",30,35,40),
 ("50","Sonho de Valsa","Chocolate e Sonho de Valsa",30,35,40),
 ("51","Ouro Branco","Chocolate branco e Ouro Branco",30,35,40),
 ("52","Doritos","Molho de tomate, mussarela, cheddar e Doritos",32,37,44),
 ("53","Sertaneja","Molho de tomate, mussarela, carne de sol, bacon e cebola",32,37,44),
]
BORDAS = [("Catupiry",4),("Cheddar",5),("Doce de Leite",5),("Chocolate Branco",6),
          ("Chocolate",6),("Cream Cheese",6),("Catupiry Original",9)]
SAND_ARABE = [("X-Burger",10.50),("X-Calabresa",13),("X-Calabresa Eggs",13.50),
              ("X-Bacon",14.50),("X-Tudo",14.50),("X-Tudo Frango",14.50)]
SAND_BOLA = [("Hamburger",10.50),("Misto",10.50),("X-Burger",10.50),("X-Calabresa",12.50),
             ("X-Calabresa Eggs",13),("X-Bacon",13),("X-Bacon Eggs",13.50),("Franguinho",14),
             ("Frango Catupiry",14.50),("Frango Bacon",14.50),("X-Tudo",13.50),
             ("X-Tudo Frango",13.50),("Nordestino",16)]
BEBIDAS = [("Refrigerante 2L (Coca/Guaraná/Fanta Uva/Fanta Laranja/Cajuína)",14),
           ("Refrigerante 1L (Sukita/Pepsi/Guaraná)",8),
           ("Refrigerante 1L (Cajuína/Coca-Cola)",9),
           ("Coca-Cola Zero 1L",9),("Refrigerante Lata",5),
           ("Skol 300ml",4),("Skol Lata",4),
           ("Água Mineral com Gás",3),("Água Mineral sem Gás",2)]
VITAMINAS = [(f"Vitamina de {s}",6) for s in ["Cajá","Goiaba","Graviola","Manga","Morango","Maracujá"]]

def seed(conn):
    if conn.execute("SELECT COUNT(*) c FROM categorias").fetchone()["c"]:
        return
    cfg = {"nome_loja":"Telepizza","endereco_loja":"Av. Osório de Paiva, 5868 - Granja Portugal, Fortaleza-CE",
           "telefone_loja":"","taxa_entrega_padrao":"0","regra_metade":"maior"}
    for k,v in cfg.items():
        conn.execute("INSERT OR IGNORE INTO config VALUES(?,?)",(k,v))
    tam = {}
    for i,(nome,sigla) in enumerate([("Pequena","P"),("Média","M"),("Grande","G")]):
        cur = conn.execute("INSERT INTO tamanhos(nome,sigla,ordem) VALUES(?,?,?)",(nome,sigla,i))
        tam[sigla] = cur.lastrowid
    cats = {}
    for i,nome in enumerate(["Pizzas","Sanduíches Pão Árabe","Sanduíches Pão Bola/Brioche","Bebidas","Vitaminas"]):
        cur = conn.execute("INSERT INTO categorias(nome,ordem) VALUES(?,?)",(nome,i))
        cats[nome] = cur.lastrowid
    for i,(num,nome,desc,p,m,g) in enumerate(PIZZAS):
        cur = conn.execute("INSERT INTO produtos(categoria_id,nome,descricao,tipo,ordem) VALUES(?,?,?,'pizza',?)",
                           (cats["Pizzas"], f"{num} - {nome}", desc, i))
        pid = cur.lastrowid
        for sigla,preco in (("P",p),("M",m),("G",g)):
            if preco is not None:
                conn.execute("INSERT INTO precos VALUES(?,?,?)",(pid,tam[sigla],preco))
    for cat, itens in [("Sanduíches Pão Árabe",SAND_ARABE),("Sanduíches Pão Bola/Brioche",SAND_BOLA),
                       ("Bebidas",BEBIDAS),("Vitaminas",VITAMINAS)]:
        for i,(nome,preco) in enumerate(itens):
            conn.execute("INSERT INTO produtos(categoria_id,nome,tipo,preco,ordem) VALUES(?,?,'item',?,?)",
                         (cats[cat],nome,preco,i))
    for nome,preco in BORDAS:
        conn.execute("INSERT INTO bordas(nome,preco) VALUES(?,?)",(nome,preco))
    conn.commit()

def init():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    conn = db(); conn.executescript(SCHEMA); seed(conn); conn.close()

# ---------------------------------------------------------------- helpers
def rows(cur): return [dict(r) for r in cur.fetchall()]
def get_config(conn):
    return {r["chave"]: r["valor"] for r in conn.execute("SELECT * FROM config")}

def cardapio(conn, somente_ativos=True):
    cats = rows(conn.execute("SELECT * FROM categorias WHERE ativa=1 ORDER BY ordem,nome"))
    tams = rows(conn.execute("SELECT * FROM tamanhos ORDER BY ordem"))
    sql = "SELECT * FROM produtos" + (" WHERE ativo=1" if somente_ativos else "") + " ORDER BY ordem,nome"
    prods = rows(conn.execute(sql))
    precos = {}
    for r in conn.execute("SELECT * FROM precos"):
        precos.setdefault(r["produto_id"], {})[str(r["tamanho_id"])] = r["preco"]
    for p in prods:
        p["precos"] = precos.get(p["id"], {})
    return {"categorias":cats,"tamanhos":tams,"produtos":prods,
            "bordas":rows(conn.execute("SELECT * FROM bordas WHERE ativa=1 ORDER BY preco,nome")),
            "config":get_config(conn)}

def preco_pizza(conn, produto_id, tamanho_id):
    r = conn.execute("SELECT preco FROM precos WHERE produto_id=? AND tamanho_id=?",
                     (produto_id,tamanho_id)).fetchone()
    return r["preco"] if r else None

def montar_itens(conn, itens):
    """Valida e precifica os itens no servidor. Retorna (lista, subtotal)."""
    regra = get_config(conn).get("regra_metade","maior")
    if not isinstance(itens, list):
        raise ValueError("Pedido sem itens.")
    out, subtotal = [], 0.0
    for it in itens:
        if not isinstance(it, dict) or not it.get("produto_id"):
            raise ValueError("Item do pedido inválido.")
        qtd_bruta = it.get("qtd",1)
        if isinstance(qtd_bruta, bool) or not isinstance(qtd_bruta, int) or qtd_bruta < 1:
            raise ValueError("Quantidade do item deve ser um número inteiro a partir de 1.")
        qtd = qtd_bruta
        obs = texto(it.get("obs"))
        prod = conn.execute("SELECT * FROM produtos WHERE id=? AND ativo=1",(it["produto_id"],)).fetchone()
        if not prod:
            raise ValueError("Produto não encontrado ou desativado.")
        if prod["tipo"] == "pizza":
            if not it.get("tamanho_id"):
                raise ValueError("Escolha o tamanho da pizza.")
            tam = conn.execute("SELECT * FROM tamanhos WHERE id=?",(it["tamanho_id"],)).fetchone()
            if not tam: raise ValueError("Tamanho inválido.")
            p1 = preco_pizza(conn, prod["id"], tam["id"])
            if p1 is None: raise ValueError(f"{prod['nome']} não é vendida no tamanho {tam['nome']}.")
            desc = f"Pizza {tam['nome']} - {prod['nome']}"
            preco = p1
            if it.get("metade2_id"):
                prod2 = conn.execute("SELECT * FROM produtos WHERE id=? AND ativo=1 AND tipo='pizza'",
                                     (it["metade2_id"],)).fetchone()
                if not prod2: raise ValueError("Segundo sabor inválido.")
                p2 = preco_pizza(conn, prod2["id"], tam["id"])
                if p2 is None: raise ValueError(f"{prod2['nome']} não é vendida no tamanho {tam['nome']}.")
                preco = max(p1,p2) if regra == "maior" else (p1+p2)/2
                desc = f"Pizza {tam['nome']} 1/2 {prod['nome']} + 1/2 {prod2['nome']}"
            if it.get("borda_id"):
                b = conn.execute("SELECT * FROM bordas WHERE id=? AND ativa=1",(it["borda_id"],)).fetchone()
                if not b: raise ValueError("Borda inválida.")
                preco += b["preco"]
                desc += f" | Borda {b['nome']}"
        else:
            preco = prod["preco"] or 0
            desc = prod["nome"]
        preco = r2(preco)
        out.append({"descricao":desc,"qtd":qtd,"preco_unit":preco,"obs":obs})
        subtotal += preco*qtd
    return out, r2(subtotal)

def pedido_com_itens(conn, pid):
    p = conn.execute("SELECT * FROM pedidos WHERE id=?",(pid,)).fetchone()
    if not p: return None
    d = dict(p)
    d["itens"] = rows(conn.execute("SELECT * FROM pedido_itens WHERE pedido_id=? ORDER BY id",(pid,)))
    return d

STATUS = ["recebido","preparando","saiu_entrega","entregue","cancelado"]
PAGAMENTOS = ["dinheiro","pix","cartao_credito","cartao_debito"]

# ---------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers(); self.wfile.write(body)
    def body_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not n: return {}
        dados = json.loads(self.rfile.read(n).decode("utf-8"))
        if not isinstance(dados, dict):
            raise ValueError("Dados inválidos.")
        return dados
    def do_GET(self): self.route("GET")
    def do_POST(self): self.route("POST")
    def do_PUT(self): self.route("PUT")
    def do_PATCH(self): self.route("PATCH")
    def do_DELETE(self): self.route("DELETE")

    def route(self, method):
        u = urlparse(self.path); path = u.path; q = {k:v[0] for k,v in parse_qs(u.query).items()}
        try:
            if path.startswith("/api/"):
                if method == "GET":
                    self.api(method, path, q)
                else:
                    with TRAVA_ESCRITA:
                        self.api(method, path, q)
            elif method == "GET":
                self.static(path)
            else:
                self.send_json({"erro":"não encontrado"},404)
        except ValueError as e:
            self.send_json({"erro":str(e)},400)
        except Exception as e:
            self.send_json({"erro":f"Erro interno: {e}"},500)

    def static(self, path):
        if path in ("/",""): path = "/index.html"
        fp = os.path.normpath(os.path.join(PUBLIC, path.lstrip("/")))
        if not fp.startswith(PUBLIC) or not os.path.isfile(fp):
            self.send_json({"erro":"não encontrado"},404); return
        tipos = {".html":"text/html; charset=utf-8",".js":"text/javascript; charset=utf-8",
                 ".css":"text/css; charset=utf-8",".png":"image/png",".jpg":"image/jpeg",".svg":"image/svg+xml"}
        data = open(fp,"rb").read()
        self.send_response(200)
        self.send_header("Content-Type", tipos.get(os.path.splitext(fp)[1], "application/octet-stream"))
        # Sem cache: depois de atualizar o sistema, o navegador não pode
        # continuar abrindo a interface antiga guardada.
        self.send_header("Cache-Control","no-cache")
        self.send_header("Content-Length",str(len(data))); self.end_headers(); self.wfile.write(data)

    def api(self, method, path, q):
        conn = db()
        try:
            m = re.match(r"^/api/pedidos/(\d+)(/status)?$", path)
            mp = re.match(r"^/api/produtos/(\d+)$", path)
            mc = re.match(r"^/api/categorias/(\d+)$", path)
            mb = re.match(r"^/api/bordas/(\d+)$", path)

            if path == "/api/cardapio" and method == "GET":
                return self.send_json(cardapio(conn, q.get("todos") != "1"))

            if path == "/api/config":
                if method == "GET": return self.send_json(get_config(conn))
                if method == "PUT":
                    permitidas = {"nome_loja","endereco_loja","telefone_loja",
                                  "taxa_entrega_padrao","regra_metade"}
                    for k,v in self.body_json().items():
                        if k not in permitidas:
                            raise ValueError(f"Configuração desconhecida: {k}.")
                        if k == "regra_metade" and v not in ("maior","media"):
                            raise ValueError("Regra da metade-metade inválida.")
                        if k == "taxa_entrega_padrao":
                            v = f"{r2(valor_numero(v,'a taxa de entrega padrão',0)):.2f}"
                        conn.execute("INSERT INTO config VALUES(?,?) ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor",(k,str(v)))
                    conn.commit(); return self.send_json(get_config(conn))

            if path == "/api/categorias" and method == "POST":
                d = self.body_json()
                if not texto(d.get("nome")): raise ValueError("Informe o nome da categoria.")
                cur = conn.execute("INSERT INTO categorias(nome,ordem) VALUES(?,?)",(texto(d["nome"]), d.get("ordem",99)))
                conn.commit(); return self.send_json({"id":cur.lastrowid},201)
            if mc and method == "PUT":
                d = self.body_json()
                if not texto(d.get("nome")): raise ValueError("Informe o nome da categoria.")
                cur = conn.execute("UPDATE categorias SET nome=?, ativa=? WHERE id=?",
                             (texto(d["nome"]), 1 if d.get("ativa",True) else 0, mc.group(1)))
                conn.commit()
                if not cur.rowcount: return self.send_json({"erro":"categoria não encontrada"},404)
                return self.send_json({"ok":True})

            if path == "/api/bordas" and method == "POST":
                d = self.body_json()
                if not texto(d.get("nome")): raise ValueError("Informe o nome da borda.")
                cur = conn.execute("INSERT INTO bordas(nome,preco) VALUES(?,?)",
                                   (texto(d["nome"]), r2(valor_numero(d.get("preco"),"o preço da borda",0))))
                conn.commit(); return self.send_json({"id":cur.lastrowid},201)
            if mb and method == "PUT":
                d = self.body_json()
                if not texto(d.get("nome")): raise ValueError("Informe o nome da borda.")
                cur = conn.execute("UPDATE bordas SET nome=?, preco=?, ativa=? WHERE id=?",
                             (texto(d["nome"]), r2(valor_numero(d.get("preco"),"o preço da borda",0)),
                              1 if d.get("ativa",True) else 0, mb.group(1)))
                conn.commit()
                if not cur.rowcount: return self.send_json({"erro":"borda não encontrada"},404)
                return self.send_json({"ok":True})

            if path == "/api/produtos" and method == "POST":
                return self.salvar_produto(conn, None)
            if mp and method == "PUT":
                return self.salvar_produto(conn, int(mp.group(1)))
            if mp and method == "DELETE":
                cur = conn.execute("UPDATE produtos SET ativo=0 WHERE id=?",(mp.group(1),))
                conn.commit()
                if not cur.rowcount: return self.send_json({"erro":"item não encontrado"},404)
                return self.send_json({"ok":True})

            if path == "/api/clientes":
                if method == "GET":
                    busca = q.get('busca','')
                    digitos = re.sub(r"\D","",busca)
                    def sem_acento(s):
                        import unicodedata
                        return "".join(c for c in unicodedata.normalize("NFKD",s or "")
                                       if not unicodedata.combining(c)).lower()
                    achados = []
                    for c in rows(conn.execute("SELECT * FROM clientes ORDER BY nome")):
                        tel = re.sub(r"\D","",c["telefone"] or "")
                        # Telefone casa pelo final completo (DDD+número), não só
                        # pelos 8 últimos dígitos, para não trazer cliente errado.
                        por_tel = len(digitos) >= 8 and tel and (tel.endswith(digitos) or digitos.endswith(tel))
                        if sem_acento(busca) in sem_acento(c["nome"]) or por_tel:
                            achados.append(c)
                    return self.send_json(achados[:50])
                if method == "POST":
                    d = self.body_json()
                    if not texto(d.get("nome")): raise ValueError("Informe o nome do cliente.")
                    cur = conn.execute("INSERT INTO clientes(nome,telefone,endereco,bairro,referencia,obs) VALUES(?,?,?,?,?,?)",
                        (texto(d["nome"]), texto(d.get("telefone")), texto(d.get("endereco")),
                         texto(d.get("bairro")), texto(d.get("referencia")), texto(d.get("obs"))))
                    conn.commit(); return self.send_json({"id":cur.lastrowid},201)

            if path == "/api/pedidos" and method == "POST":
                d = self.body_json()
                itens, subtotal = montar_itens(conn, d.get("itens") or [])
                if not itens: raise ValueError("Pedido sem itens.")
                tipo = d.get("tipo","delivery")
                if tipo not in ("delivery","balcao","mesa"): raise ValueError("Tipo de pedido inválido.")
                if tipo == "delivery" and not texto(d.get("endereco")):
                    raise ValueError("Informe o endereço de entrega.")
                if tipo == "mesa" and not texto(d.get("mesa")):
                    raise ValueError("Informe o número da mesa.")
                taxa = r2(valor_numero(d.get("taxa_entrega",0),"a taxa de entrega",0)) if tipo == "delivery" else 0
                desconto = r2(valor_numero(d.get("desconto",0),"o desconto",0))
                if desconto > r2(subtotal + taxa):
                    raise ValueError("O desconto não pode ser maior que o valor do pedido.")
                total = r2(subtotal + taxa - desconto)
                pagamento = d.get("pagamento","dinheiro")
                if pagamento not in PAGAMENTOS: raise ValueError("Forma de pagamento inválida.")
                troco_para = r2(valor_numero(d.get("troco_para",0),"o troco para",0)) if pagamento == "dinheiro" else 0
                if 0 < troco_para < total:
                    raise ValueError("O valor do troco para é menor que o total do pedido.")
                cliente_id = d.get("cliente_id")
                if cliente_id is not None and not conn.execute(
                        "SELECT id FROM clientes WHERE id=?",(cliente_id,)).fetchone():
                    cliente_id = None
                if tipo == "delivery" and d.get("salvar_cliente") and texto(d.get("cliente_nome")):
                    tel = re.sub(r"\D","", texto(d.get("telefone")))
                    ex = None
                    if len(tel) >= 8:
                        for c in conn.execute("SELECT id,telefone FROM clientes"):
                            tel_c = re.sub(r"\D","", c["telefone"] or "")
                            if tel_c and (tel_c.endswith(tel) or tel.endswith(tel_c)):
                                ex = c; break
                    if ex:
                        cliente_id = ex["id"]
                        conn.execute("UPDATE clientes SET nome=?, endereco=?, bairro=?, referencia=? WHERE id=?",
                            (texto(d["cliente_nome"]), texto(d.get("endereco")), texto(d.get("bairro")),
                             texto(d.get("referencia")), cliente_id))
                    else:
                        cur = conn.execute("INSERT INTO clientes(nome,telefone,endereco,bairro,referencia) VALUES(?,?,?,?,?)",
                            (texto(d["cliente_nome"]), texto(d.get("telefone")), texto(d.get("endereco")),
                             texto(d.get("bairro")), texto(d.get("referencia"))))
                        cliente_id = cur.lastrowid
                numero = (conn.execute("SELECT COALESCE(MAX(numero),0)+1 n FROM pedidos WHERE date(criado_em)=date('now','localtime')").fetchone()["n"])
                cur = conn.execute("""INSERT INTO pedidos(numero,tipo,mesa,cliente_id,cliente_nome,telefone,endereco,bairro,referencia,
                    subtotal,taxa_entrega,desconto,total,pagamento,troco_para,obs) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (numero,tipo,texto(d.get("mesa")),cliente_id,texto(d.get("cliente_nome")),texto(d.get("telefone")),
                     texto(d.get("endereco")),texto(d.get("bairro")),texto(d.get("referencia")),
                     subtotal,taxa,desconto,total,pagamento,troco_para,texto(d.get("obs"))))
                pid = cur.lastrowid
                for it in itens:
                    conn.execute("INSERT INTO pedido_itens(pedido_id,descricao,qtd,preco_unit,obs) VALUES(?,?,?,?,?)",
                                 (pid,it["descricao"],it["qtd"],it["preco_unit"],it["obs"]))
                conn.commit()
                return self.send_json(pedido_com_itens(conn,pid),201)

            if path == "/api/pedidos" and method == "GET":
                dia = data_valida(q["data"]) if q.get("data") else date.today().isoformat()
                sql = "SELECT * FROM pedidos WHERE date(criado_em)=?"
                args = [dia]
                if q.get("status"):
                    sql += " AND status=?"; args.append(q["status"])
                sql += " ORDER BY id DESC"
                lista = rows(conn.execute(sql,args))
                for p in lista:
                    p["itens"] = rows(conn.execute("SELECT * FROM pedido_itens WHERE pedido_id=? ORDER BY id",(p["id"],)))
                return self.send_json(lista)

            if m and method == "GET":
                p = pedido_com_itens(conn,int(m.group(1)))
                return self.send_json(p or {"erro":"pedido não encontrado"}, 200 if p else 404)
            if m and m.group(2) and method == "PATCH":
                d = self.body_json(); st = d.get("status")
                if st not in STATUS: raise ValueError("Status inválido.")
                atual = conn.execute("SELECT status FROM pedidos WHERE id=?",(m.group(1),)).fetchone()
                if not atual: return self.send_json({"erro":"pedido não encontrado"},404)
                if atual["status"] in ("entregue","cancelado") and st != atual["status"]:
                    raise ValueError("Pedido já finalizado/cancelado não muda de status.")
                conn.execute("UPDATE pedidos SET status=?, atualizado_em=datetime('now','localtime') WHERE id=?",(st,m.group(1)))
                conn.commit(); return self.send_json(pedido_com_itens(conn,int(m.group(1))))

            if path == "/api/caixa/resumo" and method == "GET":
                dia = data_valida(q["data"]) if q.get("data") else date.today().isoformat()
                return self.send_json(self.resumo_caixa(conn, dia))
            if path == "/api/caixa/fechar" and method == "POST":
                d = self.body_json()
                dia = data_valida(d["data"]) if d.get("data") else date.today().isoformat()
                res = self.resumo_caixa(conn, dia)
                # Fechar de novo o mesmo dia atualiza o registro, não duplica.
                existe = conn.execute("SELECT id FROM fechamentos WHERE data=? ORDER BY id LIMIT 1",(dia,)).fetchone()
                if existe:
                    conn.execute("UPDATE fechamentos SET total=?, qtd_pedidos=?, detalhe=?, criado_em=datetime('now','localtime') WHERE id=?",
                                 (res["total"],res["qtd_pedidos"],json.dumps(res,ensure_ascii=False),existe["id"]))
                else:
                    conn.execute("INSERT INTO fechamentos(data,total,qtd_pedidos,detalhe) VALUES(?,?,?,?)",
                                 (dia,res["total"],res["qtd_pedidos"],json.dumps(res,ensure_ascii=False)))
                conn.commit(); res["fechado"] = True
                return self.send_json(res)

            if path == "/api/relatorios" and method == "GET":
                fim = data_valida(q["fim"],"data final") if q.get("fim") else date.today().isoformat()
                ini = data_valida(q["inicio"],"data inicial") if q.get("inicio") else fim
                if ini > fim: raise ValueError("A data inicial não pode ser depois da data final.")
                base = "FROM pedidos WHERE date(criado_em) BETWEEN ? AND ? AND status!='cancelado'"
                tot = conn.execute(f"SELECT COUNT(*) qtd, COALESCE(SUM(total),0) total, COALESCE(SUM(taxa_entrega),0) taxas {base}",(ini,fim)).fetchone()
                por_dia = rows(conn.execute(f"SELECT date(criado_em) dia, COUNT(*) qtd, SUM(total) total {base} GROUP BY dia ORDER BY dia",(ini,fim)))
                por_pag = rows(conn.execute(f"SELECT pagamento, COUNT(*) qtd, SUM(total) total {base} GROUP BY pagamento",(ini,fim)))
                por_tipo = rows(conn.execute(f"SELECT tipo, COUNT(*) qtd, SUM(total) total {base} GROUP BY tipo",(ini,fim)))
                top = rows(conn.execute("""SELECT i.descricao, SUM(i.qtd) qtd, SUM(i.qtd*i.preco_unit) valor
                    FROM pedido_itens i JOIN pedidos p ON p.id=i.pedido_id
                    WHERE date(p.criado_em) BETWEEN ? AND ? AND p.status!='cancelado'
                    GROUP BY i.descricao ORDER BY qtd DESC LIMIT 15""",(ini,fim)))
                return self.send_json({"inicio":ini,"fim":fim,"qtd_pedidos":tot["qtd"],"total":r2(tot["total"]),
                    "taxas_entrega":r2(tot["taxas"]),"ticket_medio":r2(tot["total"]/tot["qtd"]) if tot["qtd"] else 0,
                    "por_dia":por_dia,"por_pagamento":por_pag,"por_tipo":por_tipo,"mais_vendidos":top})

            if path == "/api/backup" and method == "GET":
                nome = f"backup-{datetime.now():%Y-%m-%d-%H%M%S}.db"
                destino = os.path.join(BACKUP_DIR, f".download-{os.getpid()}-{threading.get_ident()}.db")
                conn.commit()
                src = sqlite3.connect(DB_PATH); dst = sqlite3.connect(destino)
                with dst: src.backup(dst)
                src.close(); dst.close()
                try:
                    data = open(destino,"rb").read()
                finally:
                    os.remove(destino)
                self.send_response(200)
                self.send_header("Content-Type","application/octet-stream")
                self.send_header("Content-Disposition",f'attachment; filename="{nome}"')
                self.send_header("Content-Length",str(len(data))); self.end_headers(); self.wfile.write(data)
                return
            if path == "/api/backup/criar" and method == "POST":
                nome = f"backup-{datetime.now():%Y-%m-%d-%H%M%S-%f}.db"
                destino = os.path.join(BACKUP_DIR, nome)
                src = sqlite3.connect(DB_PATH); dst = sqlite3.connect(destino)
                with dst: src.backup(dst)
                src.close(); dst.close()
                return self.send_json({"ok":True,"arquivo":f"backup/{nome}"})

            return self.send_json({"erro":"rota não encontrada"},404)
        finally:
            conn.close()

    def salvar_produto(self, conn, pid):
        d = self.body_json()
        nome = texto(d.get("nome"))
        if not nome: raise ValueError("Informe o nome do item.")
        tipo = d.get("tipo","item")
        if tipo not in ("item","pizza"): raise ValueError("Tipo de item inválido.")
        if not conn.execute("SELECT id FROM categorias WHERE id=?",(d.get("categoria_id"),)).fetchone():
            raise ValueError("Categoria inválida.")
        if pid is not None and not conn.execute("SELECT id FROM produtos WHERE id=?",(pid,)).fetchone():
            return self.send_json({"erro":"item não encontrado"},404)
        preco_item = None
        precos_pizza = {}
        if tipo == "item":
            preco_item = r2(valor_numero(d.get("preco"),"o preço do item",0))
        else:
            tamanhos = {r["id"] for r in conn.execute("SELECT id FROM tamanhos")}
            for tam_id, preco in (d.get("precos") or {}).items():
                if preco is None or str(preco) == "":
                    continue
                if int(tam_id) not in tamanhos:
                    raise ValueError("Tamanho inválido no preço da pizza.")
                precos_pizza[int(tam_id)] = r2(valor_numero(preco,"o preço da pizza",0))
            if not precos_pizza:
                raise ValueError("Informe o preço da pizza em pelo menos um tamanho.")
        novo = pid is None
        if novo:
            cur = conn.execute("INSERT INTO produtos(categoria_id,nome,descricao,tipo,preco,ativo,ordem) VALUES(?,?,?,?,?,?,?)",
                (d["categoria_id"],nome,texto(d.get("descricao")),tipo,preco_item,
                 1 if d.get("ativo",True) else 0, d.get("ordem",99)))
            pid = cur.lastrowid
        else:
            conn.execute("UPDATE produtos SET categoria_id=?,nome=?,descricao=?,tipo=?,preco=?,ativo=? WHERE id=?",
                (d["categoria_id"],nome,texto(d.get("descricao")),tipo,preco_item,
                 1 if d.get("ativo",True) else 0, pid))
        if tipo == "pizza":
            conn.execute("DELETE FROM precos WHERE produto_id=?",(pid,))
            for tam_id, preco in precos_pizza.items():
                conn.execute("INSERT INTO precos VALUES(?,?,?)",(pid,tam_id,preco))
        conn.commit()
        return self.send_json({"id":pid}, 201 if novo else 200)

    def resumo_caixa(self, conn, dia):
        base = "FROM pedidos WHERE date(criado_em)=? AND status!='cancelado'"
        tot = conn.execute(f"SELECT COUNT(*) qtd, COALESCE(SUM(total),0) total, COALESCE(SUM(taxa_entrega),0) taxas, COALESCE(SUM(desconto),0) descontos {base}",(dia,)).fetchone()
        por_pag = rows(conn.execute(f"SELECT pagamento, COUNT(*) qtd, SUM(total) total {base} GROUP BY pagamento",(dia,)))
        por_status = rows(conn.execute("SELECT status, COUNT(*) qtd FROM pedidos WHERE date(criado_em)=? GROUP BY status",(dia,)))
        trocos = conn.execute(f"SELECT COALESCE(SUM(troco_para-total),0) t {base} AND pagamento='dinheiro' AND troco_para>total",(dia,)).fetchone()["t"]
        return {"data":dia,"qtd_pedidos":tot["qtd"],"total":r2(tot["total"]),"taxas_entrega":r2(tot["taxas"]),
                "descontos":r2(tot["descontos"]),"troco_a_devolver":r2(trocos),
                "por_pagamento":por_pag,"por_status":por_status}

def criar_servidor(porta=None):
    """Inicializa o banco e devolve o servidor HTTP pronto (sem bloquear).
    Usado pelo abrir_sistema.py (janela própria) e pelo modo servidor abaixo.
    Escuta em 0.0.0.0 para o celular/outro PC da rede local também acessar."""
    init()
    return ThreadingHTTPServer(("0.0.0.0", PORT if porta is None else porta), Handler)

if __name__ == "__main__":
    srv = criar_servidor()
    print(f"Sistema de Pizzaria rodando em http://localhost:{PORT}  (Ctrl+C para parar)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrado.")
