from flask import Flask, render_template, request, session, redirect
from flask_babel import Babel, _
import datetime
import json
import os
from dotenv import load_dotenv

# Tohle řekne Pythonu: "Najdi soubor .env a načti z něj všechna tajná data"
load_dotenv() 

# Takhle si pak heslo vytáhneš, když ho budeš potřebovat porovnat
skutecne_heslo = os.getenv("ADMIN_HESLO")
bonus_heslo = os.getenv("FUN")

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")# (nebo si to časem dej taky do .env)
app.config['PERMANENT_SESSION_LIFETIME'] =datetime.timedelta(days=730)


def lang():
    return session.get('jazyk', 'cs')
    
babel = Babel(app, locale_selector=lang)


@app.after_request
def statistika_navstev(response):
    if response.status_code != 200:
        return response

    if request.path.startswith('/static') or request.path.startswith('/spravce') or request.path.startswith('/set_lang') or request.path == '/favicon.ico':
        return response

    ua = request.headers.get('User-Agent', '').lower()
    botici = ('bot', 'crawl', 'spider', 'slurp', 'curl', 'python')
    if any(slovo in ua for slovo in botici) or ua == '':
        return response

    ted = datetime.datetime.now(datetime.timezone.utc)
    ted_ts = ted.timestamp()
    novy_den = session.get('navsteva_do', 0) < ted_ts
    novy_rok = session.get('unikatni_do', 0) < ted_ts

    if novy_den or novy_rok:
        if os.path.exists('statistiky.json'):
            with open('statistiky.json', 'r', encoding='utf-8') as f:
                stats = json.load(f)
        else:
            stats = {}

        rok = str(ted.year)       # např. "2026"
        mesic = str(ted.month)   # např. "12"

        # Zajistí, že existuje rok i podslovník 'mesice':
        stats.setdefault(rok, {'unikatni_navstevy_za_rok': 0, 'navstevnost_mesice_neunikatni': {}})
        stats[rok]['navstevnost_mesice_neunikatni'].setdefault(mesic, 0)

        if novy_den:
            stats[rok]['navstevnost_mesice_neunikatni'][mesic] += 1

        if novy_rok:
            stats[rok]['unikatni_navstevy_za_rok'] += 1

        session['navsteva_do'] = (ted + datetime.timedelta(hours=24)).timestamp()
        session['unikatni_do'] = (ted + datetime.timedelta(days=365)).timestamp()
        session.permanent = True

        with open('statistiky.json', 'w', encoding='utf-8') as f:
            json.dump(stats, f, ensure_ascii=False, indent=4)

    return response


@app.route('/set_lang/<jazyk>')
def zmenit_jazyk(jazyk):
    session['jazyk']=jazyk
    return redirect('/')
# Cesta 1: Úvodní stránka (index.html)
@app.route('/')
def home():
    with open('koncerty.json', 'r', encoding='utf-8') as f:
        seznamkoncertu = json.load(f)

    dnes = datetime.datetime.now().date()
    aktualni_koncerty = []
    for koncert in seznamkoncertu:
        datum_koncertu=datetime.datetime.strptime(koncert['datum'],"%d.%m.%Y").date()
        if datum_koncertu>=dnes :
            aktualni_koncerty.append(koncert)
    return render_template('index.html',koncerty_do_html=aktualni_koncerty)

# Cesta 2: Koncerty (koncerty.html)
@app.route('/koncerty')
def koncerty():
    with open('koncerty.json', 'r', encoding='utf-8') as f:
        seznamkoncertu = json.load(f)

    dnes = datetime.datetime.now().date()
    
    # Filter concerts based on date
    aktualni_koncerty = []
    staré_koncerty = []
    
    for koncert in seznamkoncertu:
        datum_koncertu=datetime.datetime.strptime(koncert['datum'],"%d.%m.%Y").date()
        if datum_koncertu >= dnes:
            aktualni_koncerty.append(koncert)
        else:
            staré_koncerty.append(koncert)

    # Default to showing current concerts, but allow filtering via URL parameter
    filter_type = request.args.get('filter', 'current')
    
    if filter_type == 'old':
        koncerty_do_html = staré_koncerty
        filter_label = _('Staré')
    else:
        koncerty_do_html = aktualni_koncerty
        filter_label = _('Aktuální')

    return render_template('koncerty.html', koncerty_do_html=koncerty_do_html, filter_label=filter_label)

# Cesta 3: Hudba (hudba.html)
@app.route('/hudba')
def hudba():
    with open('pisnicky.json', 'r', encoding='utf-8') as f:
        seznam_pisnicek = json.load(f)
    return render_template('pisne.html', pisnicky_do_html=seznam_pisnicek)

@app.route('/galerie')
def galerie():
    with open('galerie.json','r',encoding='utf-8') as f:
        alba=json.load(f)
    return render_template('galerie.html',alba_do_html=alba)

@app.route('/novinky')
def novinky():
    with open('novinky.json','r',encoding='utf-8') as f:
        novi=json.load(f)
    return render_template('novinky.html', novinky_do_html=novi)

# Ty špičaté závorky <id_alba> říkají Flasku, že cokoliv uživatel zadá za /galerie/,
# má vzít a vložit to do proměnné id_alba
@app.route('/galerie/<id_alba>')
def detail_alba(id_alba):
    # 1. Načteme celou naši JSON databázi
    with open('galerie.json', 'r', encoding='utf-8') as f:
        vsechna_alba = json.load(f)
        
    # 2. Musíme najít to konkrétní album, na které uživatel kliknul
    hledane_album = None
    for album in vsechna_alba:
        if album['id'] == id_alba:
            hledane_album = album
            break
            
    # 3. Pokud někdo zadal do adresy nesmysl, pošleme chybovou hlášku
    if hledane_album is None:
        return "Album nenalezeno", 404
        
    # 4. Pokud jsme ho našli, pošleme jen to JEDNO album do nové šablony
    return render_template('album_detail.html', album=hledane_album)

@app.route('/spravce',methods=['GET','POST'])
def spravce():

    if request.method == 'POST':
        zadane_heslo = request.form.get('heslo')
        if zadane_heslo == skutecne_heslo :
            session.permanent = True  # Tímto zapneš ten 30minutový odpočet!
            session['spravce_do']=(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=30)).timestamp()

    aktualni_cas = datetime.datetime.now(datetime.timezone.utc).timestamp()
    vyprsi = session.get('spravce_do')
    
    if vyprsi is not None and vyprsi > aktualni_cas :
        # TADY BUDE ADMINISTRACE - uživatel má vstupenku
        return render_template('admin_dashboard.html') 
    else:
        session.pop('spravce_do', None)
        # Zobrazení přihlašovacího formuláře (stránka, kterou už máš hotovou)
        return render_template('login_page.html')

@app.route('/bonus',methods=['GET','POST'] )
def bonus():
    if request.method == 'POST':
            zadane_heslo = request.form.get('heslo')
            if zadane_heslo == bonus_heslo :
                session.permanent = True  # Tímto zapneš ten 30minutový odpočet!
                session['bonus_do']=(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=360)).timestamp()

    aktualni_cas = datetime.datetime.now(datetime.timezone.utc).timestamp()
    vyprsi = session.get('bonus_do')
    if vyprsi is not None and vyprsi > aktualni_cas :
        # TADY BUDE ADMINISTRACE - uživatel má vstupenku
        return render_template('tajne_doupe.html') 
    else:
        session.pop('bonus_do', None)
        return render_template('login_page.html')



if __name__ == '__main__':
    app.run(debug=True)
