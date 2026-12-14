#!/usr/bin/env python3
"""
Translate RPG Maker MV game (Succumate) data from EN/JA to pt-BR.

Designed to run in GitHub Actions on the decoded apktool directory.
Uses argostranslate for bulk EN->PT translation, plus manual overrides
for system terms / Japanese leftovers.
"""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

# -------------------------
# Manual translations / glossary
# -------------------------

# Japanese system messages (RPG Maker defaults) -> pt-BR
JA_MESSAGES = {
    "actionFailure": "Não teve efeito em %1!",
    "actorDamage": "%1 sofreu %2 de dano!",
    "actorDrain": "%1 teve %2 %3 drenado(s)!",
    "actorGain": "%1 ganhou %2 %3!",
    "actorLoss": "%1 perdeu %2 %3!",
    "actorNoDamage": "%1 não sofreu dano!",
    "actorNoHit": "Errou! %1 não sofreu dano!",
    "actorRecovery": "%1 recuperou %2 %3!",
    "alwaysDash": "Sempre Correr",
    "bgmVolume": "Volume BGM",
    "bgsVolume": "Volume BGS",
    "buffAdd": "%2 de %1 aumentou!",
    "buffRemove": "%2 de %1 voltou ao normal!",
    "commandRemember": "Lembrar Comando",
    "counterAttack": "%1 contra-atacou!",
    "criticalToActor": "Um golpe doloroso!!",
    "criticalToEnemy": "Um acerto crítico!!",
    "debuffAdd": "%2 de %1 diminuiu!",
    "defeat": "%1 foi derrotado.",
    "emerge": "%1 apareceu!",
    "enemyDamage": "%1 sofreu %2 de dano!",
    "enemyDrain": "%1 teve %2 %3 drenado(s)!",
    "enemyGain": "%1 ganhou %2 %3!",
    "enemyLoss": "%1 perdeu %2 %3!",
    "enemyNoDamage": "%1 não sofreu dano!",
    "enemyNoHit": "Errou! %1 não sofreu dano!",
    "enemyRecovery": "%1 recuperou %2 %3!",
    "escapeFailure": "Mas não conseguiu escapar!",
    "escapeStart": "%1 começou a fugir!",
    "evasion": "%1 esquivou do ataque!",
    "expNext": "Para o Próximo %1",
    "expTotal": "Atual %1",
    "file": "Arquivo",
    "levelUp": "%1 subiu para %2 %3!",
    "loadMessage": "Carregar qual arquivo?",
    "magicEvasion": "%1 anulou a magia!",
    "magicReflection": "%1 refletiu a magia!",
    "meVolume": "Volume ME",
    "obtainExp": "%1 %2 recebidos!",
    "obtainGold": "%1\\G encontrados!",
    "obtainItem": "%1 encontrado!",
    "obtainSkill": "%1 aprendido!",
    "partyName": "Grupo de %1",
    "possession": "Posse",
    "preemptive": "%1 tomou a iniciativa!",
    "saveMessage": "Salvar em qual arquivo?",
    "seVolume": "Volume SE",
    "substitute": "%1 protegeu %2!",
    "surprise": "%1 foi surpreendido!",
    "useItem": "%1 usa %2!",
    "victory": "%1 venceu!",
}

# Elements (Japanese in original)
ELEMENTS_PT = ["", "Físico", "Fogo", "Gelo", "Raio", "Água", "Terra", "Vento", "Luz", "Trevas"]

# Glossary for common UI terms (kept short for overflow)
GLOSSARY = {
    # System basics
    "Level": "Nível",
    "Lv": "Nv",
    "HP": "PV",
    "Nutrition": "Nutrição",
    "MP": "PM",
    "Sleepiness": "Sonolência",
    "TP": "PT",
    "Energy": "Energia",
    "Experience": "Experiência",
    "EXP": "EXP",
    # Commands
    "Fight": "Lutar",
    "Escape": "Fugir",
    "Attack": "Atacar",
    "Guard": "Defender",
    "Items": "Itens",
    "Skills": "Habilidades",
    "Equip": "Equipar",
    "Status": "Status",
    "Formation": "Formação",
    "Save": "Salvar",
    "Game End": "Encerrar",
    "Options": "Opções",
    "Weapon": "Arma",
    "Armor": "Armadura",
    "Key Items": "Itens-Chave",
    "Equipment": "Equipamento",
    "Optimize": "Otimizar",
    "Clear": "Limpar",
    "New Game": "Novo Jogo",
    "Continue": "Continuar",
    "To Title": "Tela Inicial",
    "Cancel": "Cancelar",
    "Buy": "Comprar",
    "Sell": "Vender",
    # Params
    "Max HP": "PV Máx.",
    "Max MP": "PM Máx.",
    "Courage": "Coragem",
    "Charm": "Charme",
    "M.Attack": "Atq. M.",
    "M.Defense": "Def. M.",
    "Agility": "Agilidade",
    "Luck": "Sorte",
    "Hit Rate": "Acerto",
    "Evasion": "Evasão",
    # Common
    "Yes": "Sim",
    "No": "Não",
    "On": "Ligado",
    "Off": "Desligado",
}

# Keep these as-is (names, symbols, etc.)
KEEP_AS_IS = {
    "Satou", "Kagami", "Nanjou", "Lilim", "You",
    "OK", "HP", "MP", "TP", "EXP", "Lv",
}

# Skill/armor types
SKILL_TYPES_PT = ["", "Habilidades Safadas", "Habilidades de Serviço", "Habilidades Pervertidas", "Cancelar", "", "Habilidades de Ataque", "Habilidades de Defesa", "", "", ""]
EQUIP_TYPES_PT = ["", "★", "H:", "[A]", "[D]"]
ARMOR_TYPES_PT = ["", "Equip. H", "Habilidades de Ataque", "Habilidades de Defesa"]
WEAPON_TYPES_PT = ["", "Equipamento"]

# -------------------------
# Translation engine
# -------------------------

_translator = None
_translator_kind = None

def init_translator(kind="argos"):
    global _translator, _translator_kind
    _translator_kind = kind
    if kind == "argos":
        import argostranslate.package, argostranslate.translate
        # ensure en->pt is installed
        installed = argostranslate.translate.get_installed_languages()
        en = next((l for l in installed if l.code == "en"), None)
        pt = next((l for l in installed if l.code == "pt"), None)
        if en and pt:
            _translator = en.get_translation(pt)
            print("Using argostranslate en->pt")
            return
        # try to install
        print("Installing argostranslate en->pt package...")
        argostranslate.package.update_package_index()
        available = argostranslate.package.get_available_packages()
        pkg = next((p for p in available if p.from_code == "en" and p.to_code == "pt"), None)
        if not pkg:
            raise RuntimeError("No argos en->pt package available")
        argostranslate.package.install_from_path(pkg.download())
        installed = argostranslate.translate.get_installed_languages()
        en = next((l for l in installed if l.code == "en"), None)
        pt = next((l for l in installed if l.code == "pt"), None)
        _translator = en.get_translation(pt)
        print("Argostranslate en->pt ready")
    elif kind == "google":
        from deep_translator import GoogleTranslator
        _translator = GoogleTranslator(source='auto', target='pt')
        print("Using deep-translator Google auto->pt")
    else:
        raise ValueError(kind)

# cache to avoid retranslating identical strings
_cache = {}

_translate_call_count = 0
_collect_mode = False
_collected = []

# Common Portuguese words/tokens used to detect already-translated strings.
_PT_WORD_TOKENS = [
    " você", " voce", " não", " nao ", "ção", "ções", " uma ", " um ",
    " seu ", " sua ", " meu ", " minha ", " com ", " para ", " está",
    " estão", " sao ", " são ", " foi ", " tem ", " ele ", " ela ",
    " isso", " isto", " aqui", " muito", " bem ", " mas ", " sem ",
    " até", " ate ", " já ", " também", " tambem", " quando", " onde",
    " depois", " antes", " agora", " tudo", " nada", " pouco", " mais ",
    " menos", " melhor", " pior", " porque", " então", " entao", " dela",
    " dele", " deles", " delas", " obrigado", " obrigada", " desculp",
    " dinheiro", " trabalho", " ninguém", " ninguem", " energia",
    " fome", " sono", " vigor", " direito", " esquerdo", " obrigado",
    " preciso", " consigo", " quero", " quer ", " pode ", " posso",
    " fazer", " vamos", " hoje", " amanhã", " amanha", " tarde", " noite",
    " manhã", " manha",
]
_PT_SHORT_MENU = {
    "sim", "não", "nao", "sair", "voltar", "dormir", "comer", "beber",
    "falar", "comprar", "vender", "usar", "ver", "ir", "salvar",
    "cancelar", "confirmar", "continuar", "fechar", "abrir", "pegar",
    "largar", "entrar", "sentar", "levantar", "esperar", "pensar",
    "olhar", "descansar", "treinar", "trabalhar", "estudar", "ler",
    "cozinhar", "limpar", "tomar banho", "nadar", "correr", "andar",
    "sentir", "cheirar", "lamber", "nenhum", "pronto", "feito",
    "configurações", "status", "opções", "opcoes",
}

def already_portuguese(text: str) -> bool:
    """Heuristic: True when text already looks like pt-BR (avoid MT mangling)."""
    if not isinstance(text, str) or not text:
        return False
    if not re.search(r"[A-Za-zÀ-ÿ]", text):
        return True
    # Portuguese-specific diacritics/cedilla are a strong signal (source is English).
    if re.search(r"[ãõçÃÕÇáéíóúàêôâîûÁÉÍÓÚÀÊÔÂÎÛ]", text):
        return True
    stripped = text.strip().lower()
    if stripped in _PT_SHORT_MENU:
        return True
    sl = " " + stripped + " "
    hits = sum(1 for tok in _PT_WORD_TOKENS if tok in sl)
    return hits >= 2

def translate_plain(text):
    """Translate plain English text to pt-BR. Returns translated text."""
    global _translate_call_count
    if text is None:
        return text
    if not isinstance(text, str):
        return text
    if text == "":
        return text
    # keep if only whitespace/punctuation/numbers/symbols
    stripped = text.strip()
    if not stripped:
        return text
    # if no letters (latin or japanese), keep
    if not re.search(r'[A-Za-z\u00C0-\u024F\u3040-\u30ff\u3400-\u9fff\uff66-\uff9f\u0400-\u04FF]', stripped):
        return text
    if text in _cache:
        return _cache[text]
    # glossary exact match
    if stripped in GLOSSARY and text.strip() == text:
        _cache[text] = GLOSSARY[stripped]
        return _cache[text]
    # logic string overrides (must be consistent across 111/122/etc)
    if stripped in LOGIC_STRING_OVERRIDES and text.strip() == text:
        _cache[text] = LOGIC_STRING_OVERRIDES[stripped]
        return _cache[text]
    # Already translated (curated/manual pass) — avoid MT mangling.
    if already_portuguese(text):
        _cache[text] = text
        return text

    if _collect_mode:
        _collected.append(text)
        return text

    result = None
    for attempt in range(3):
        try:
            if _translator_kind == "argos":
                result = _translator.translate(text)
            elif _translator_kind == "google":
                _translate_call_count += 1
                if _translate_call_count % 100 == 0:
                    time.sleep(0.2)
                result = _translator.translate(text)
            else:
                result = text
            break
        except Exception as e:
            print(f"  WARN translate failed (attempt {attempt+1}): {e} | {text[:80]}", file=sys.stderr)
            time.sleep(1 + attempt * 2)
            result = None
    if result is None or result == "":
        result = text
    _cache[text] = result
    return result


def batch_translate_collected(batch_size=20, sep='\n[[[S]]]\n'):
    """Translate collected strings in batches and populate cache."""
    global _collected, _translate_call_count
    # dedupe while preserving order
    seen = set()
    unique = []
    for s in _collected:
        if s in _cache or s in seen:
            continue
        stripped = s.strip()
        if stripped in GLOSSARY and s.strip() == s:
            _cache[s] = GLOSSARY[stripped]
            continue
        seen.add(s)
        unique.append(s)
    print(f"  Batch translating {len(unique)} unique strings (from {len(_collected)} collected)...")
    _collected = []

    if _translator_kind == 'argos':
        for i, s in enumerate(unique):
            if s in _cache:
                continue
            try:
                _cache[s] = _translator.translate(s)
            except Exception as e:
                print(f"  WARN argos failed: {e} | {s[:60]}", file=sys.stderr)
                _cache[s] = s
            if (i+1) % 200 == 0:
                print(f"    ... {i+1}/{len(unique)}")
        return

    if _translator_kind != 'google':
        return

    i = 0
    batch_num = 0
    while i < len(unique):
        batch = []
        chars = 0
        while i < len(unique) and len(batch) < batch_size and chars < 3500:
            batch.append(unique[i])
            chars += len(unique[i])
            i += 1
        if not batch:
            break
        batch_num += 1
        joined = sep.join(batch)
        success = False
        for attempt in range(3):
            try:
                _translate_call_count += 1
                time.sleep(0.4)  # rate-limit friendly
                translated_joined = _translator.translate(joined)
                parts = translated_joined.split(sep.strip())
                if len(parts) != len(batch):
                    parts = re.split(r'\s*\[\[\[\s*S\s*\]\]\]\s*', translated_joined)
                if len(parts) == len(batch):
                    for src, dst in zip(batch, parts):
                        dst = dst.strip('\n')
                        if dst.strip() == '':
                            dst = src
                        _cache[src] = dst
                    success = True
                    break
                else:
                    print(f"  WARN batch split mismatch ({len(parts)} vs {len(batch)}) attempt {attempt+1}", file=sys.stderr)
                    time.sleep(1)
            except Exception as e:
                print(f"  WARN batch failed (attempt {attempt+1}): {e}", file=sys.stderr)
                time.sleep(5 * (attempt + 1))
        if not success:
            # fallback: translate individually with backoff
            print(f"  Fallback to individual for batch of {len(batch)}", file=sys.stderr)
            for src in batch:
                if src in _cache:
                    continue
                ok = False
                for attempt in range(3):
                    try:
                        time.sleep(0.5)
                        _cache[src] = _translator.translate(src)
                        ok = True
                        break
                    except Exception as e2:
                        print(f"  WARN individual failed (attempt {attempt+1}): {e2} | {src[:60]}", file=sys.stderr)
                        time.sleep(5 * (attempt + 1))
                if not ok:
                    _cache[src] = src
        if batch_num % 25 == 0:
            print(f"    ... batch {batch_num}, {i}/{len(unique)} strings")
    print(f"  Batch translation done. Cache size: {len(_cache)}")

# -------------------------
# Escape-code protection
# -------------------------

# RPG Maker escape codes: \C[n], \I[n], \V[n], \N[n], \P[n], \G, \\, \$, \., \|, \!, \>, \<, \^, \{, \}
# Also MPP_MessageEX uses \n as name-window separator (literal backslash+n)
# We protect these by splitting text into code/text segments and translating only text segments.

CODE_PATTERN = re.compile(
    r'\\(?:C|I|V|N|P|G|c|i|v|n|p|g)\[\d+\]'  # \C[n], \I[n], etc.
    r'|\\[.$|!><^{}\\]'                          # \. \| \! etc. and \\
    r'|\\n'                                       # \n (name separator in MPP)
    r'|%[1-4]'                                    # %1-%4 placeholders
)

def split_codes(text):
    """Split text into [("text", str), ("code", str), ...] segments."""
    segments = []
    last = 0
    for m in CODE_PATTERN.finditer(text):
        if m.start() > last:
            segments.append(("text", text[last:m.start()]))
        segments.append(("code", m.group(0)))
        last = m.end()
    if last < len(text):
        segments.append(("text", text[last:]))
    if not segments:
        segments.append(("text", text))
    return segments

def translate_text_preserving_codes(text):
    """Translate text while preserving escape codes by splitting into segments."""
    if not text or not isinstance(text, str):
        return text
    if not CODE_PATTERN.search(text):
        return translate_plain(text)

    segments = split_codes(text)
    out = []
    for kind, seg in segments:
        if kind == "code":
            out.append(seg)
        else:
            if seg == "":
                out.append(seg)
            elif not re.search(r'[A-Za-z\u00C0-\u024F\u3040-\u30ff\u3400-\u9fff\uff66-\uff9f]', seg):
                out.append(seg)
            else:
                # Preserve leading/trailing whitespace to avoid glued words when
                # MT returns trimmed segments around escape codes.
                lead = len(seg) - len(seg.lstrip(' \t'))
                trail = len(seg) - len(seg.rstrip(' \t'))
                core = seg[lead:len(seg)-trail if trail else len(seg)]
                if not core:
                    out.append(seg)
                else:
                    translated = translate_plain(core)
                    # Ensure we don't lose boundary spaces if MT trimmed them.
                    if lead and not translated[:1].isspace():
                        translated = seg[:lead] + translated
                    if trail and not translated[-1:].isspace():
                        translated = translated + seg[len(seg)-trail:]
                    out.append(translated)
    return "".join(out)

# Protect script-like condition prefixes in choices: if(condition) or en(condition)
COND_PREFIX_RE = re.compile(r'^(if\s*\(.*?\)|en\s*\(.*?\))', re.DOTALL)

def split_choice_condition(text):
    """Split 'if(...)Text' into ('if(...)', 'Text')."""
    m = COND_PREFIX_RE.match(text)
    if m:
        return m.group(1), text[m.end():]
    return "", text

# Manual overrides for specific strings that MT handles badly.
# Keys and values are the exact string values as they appear in JSON (backslash escapes are literal chars).
MANUAL_TEXT_OVERRIDES = {
    r"\>\>Select difficulty\n [←] Easy   - Easy quota. Plenty of time.\n [→] Normal - Challenging quota. Normal difficulty.\^\n \C[14]Use the arrow keys to select difficulty!\^":
        r"\>\>Selecione a dificuldade\n [←] Fácil   - Cota fácil. Mais tempo.\n [→] Normal - Cota desafiadora. Dificuldade normal.\^\n \C[14]Use as setas para selecionar a dificuldade!\^",
}

# Logic strings used in variables/comparisons (must stay consistent)
LOGIC_STRING_OVERRIDES = {
    "Nymphomaniac": "Ninfomaníaca",
    "Submissive": "Submissa",
    "Submission": "Submissa",
    "Perverted": "Pervertida",
    "No Data": "Sem Dados",
    "Rock Bullet": "Rock Bullet",
    "Soul Vanish": "Soul Vanish",
    "Time Delay": "Time Delay",
    "Shield": "Shield",
    "Reflector": "Reflector",
    "Healing": "Healing",
    "Male": "Masculino",
    "Living alone": "Mora sozinho",
    "Spoke to themselves": "Falou sozinho",
    "Talked to a visitor": "Falou com visitante",
    "Private Tutoring Session": "Aula Particular",
    "Nanjou Masturbating": "Nanjou se masturbando",
    "Satou": "Satou",
    "Nanjou": "Nanjou",
    "Kagami": "Kagami",
    "Store Clerk": "Atendente da Loja",
    "Outdoor Couple": "Casal ao Ar Livre",
}

def translate_text(text):
    """Translate a single text string, preserving escape codes and %n."""
    if not text or not isinstance(text, str):
        return text
    if text in MANUAL_TEXT_OVERRIDES:
        return MANUAL_TEXT_OVERRIDES[text]
    stripped = text.strip()
    if not stripped:
        return text
    # no letters to translate?
    if not re.search(r'[A-Za-z\u00C0-\u024F\u3040-\u30ff\u3400-\u9fff\uff66-\uff9f]', stripped):
        return text
    cond, body = split_choice_condition(text)
    translated = translate_text_preserving_codes(body)
    return cond + translated

def translate_text_line_preserve_name(text):
    """
    Handle MPP_MessageEX name format:
    - "Name:\nDialogue..." -> translate Name (if in glossary/common) and Dialogue
    - "\n Dialogue..." -> translate Dialogue
    The \n here is the literal backslash-n escape (2 chars).
    """
    if not text or not isinstance(text, str):
        return text
    if not re.search(r'[A-Za-z\u3040-\u30ff\u3400-\u9fff\uff66-\uff9f]', text):
        return text

    # Pattern: "Name:\n..." where Name is at start
    # But be careful not to match things like "Tip:\n..."
    m = re.match(r'^([^\\:\n]{1,40}):\\n(.*)$', text, re.DOTALL)
    if m:
        name = m.group(1)
        rest = m.group(2)
        # translate name only if it's a known name or a common word; keep character names
        # Character names we keep: Satou, Kagami, Nanjou, Lilim, You
        # But also "You" should become "Você"? Let's decide.
        name_translated = translate_name(name)
        rest_translated = translate_text(rest)
        return name_translated + ":\\n" + rest_translated

    # Pattern: starts with \n (narrator line / continuation)
    # Just translate the whole thing
    return translate_text(text)

# Character/game names mapping
NAME_MAP = {
    "You": "Você",
    "Your soul": "Sua alma",
    "Sunday": "Domingo",
    "Monday": "Segunda",
    "Tuesday": "Terça",
    "Wednesday": "Quarta",
    "Thursday": "Quinta",
    "Friday": "Sexta",
    "Saturday": "Sábado",
    "Your apartment": "Seu apartamento",
    "Behind the convenience store": "Atrás da loja de conveniência",
    "Thicket": "Matagal",
    "Fidget Spinner": "Fidget Spinner",
    "Satou-san": "Satou-san",
    "Kagami-san": "Kagami-san",
    "Nanjou-san": "Nanjou-san",
    "Satou": "Satou",
    "Kagami": "Kagami",
    "Nanjou": "Nanjou",
    "Lilim": "Lilim",
    "???": "???",
}

def translate_name(name):
    name_s = name.strip()
    if name_s in NAME_MAP:
        # preserve leading/trailing spaces
        return name.replace(name_s, NAME_MAP[name_s])
    # If it's a pure ASCII name that looks like a proper name, keep it
    # but translate common words
    if name_s in GLOSSARY:
        return name.replace(name_s, GLOSSARY[name_s])
    return name

# -------------------------
# JSON walkers for RPG Maker MV
# -------------------------

def is_meaningful_text(s):
    if not isinstance(s, str):
        return False
    st = s.strip()
    if not st:
        return False
    # has at least one letter (latin or japanese)
    return bool(re.search(r'[A-Za-z\u00C0-\u024F\u3040-\u30ff\u3400-\u9fff\uff66-\uff9f]', st))

def visible_len(s):
    """Approximate visible length ignoring escape codes."""
    t = s
    t = re.sub(r'\\[CIVNPGBcivnpg]\[\d+\]', '', t)  # \C[n] etc
    t = t.replace('\\n', '')  # name separator
    t = t.replace('\\$', '')
    t = t.replace('\\.', '')
    t = t.replace('\\|', '')
    t = t.replace('\\!', '')
    t = t.replace('\\>', '')
    t = t.replace('\\<', '')
    t = t.replace('\\^', '')
    t = t.replace('\\{', '')
    t = t.replace('\\}', '')
    t = t.replace('\\\\', '')
    # %1-%4 are variable placeholders, count as a few chars
    t = re.sub(r'%([1-4])', 'XX', t)
    return len(t)

def wrap_plain_body(body, max_len=58):
    """Wrap plain body text (no name prefix) into multiple lines."""
    if visible_len(body) <= max_len:
        return [body]
    # Split by spaces but don't break escape codes
    words = []
    current = ''
    i = 0
    while i < len(body):
        # keep escape sequences together
        if body[i] == '\\' and i + 1 < len(body):
            esc_match = re.match(r'\\(?:[CIVNPGBcivnpg]\[\d+\]|[.$|!><^{}\\]|n)', body[i:])
            if esc_match:
                current += esc_match.group(0)
                i += len(esc_match.group(0))
                continue
        ch = body[i]
        if ch == ' ':
            current += ch
            words.append(current)
            current = ''
        else:
            current += ch
        i += 1
    if current:
        words.append(current)

    if not words:
        return [body]

    lines = []
    line = ''
    for w in words:
        candidate = line + w
        if line and visible_len(candidate.rstrip()) > max_len:
            lines.append(line.rstrip())
            line = w.lstrip(' ')
            if not line:
                line = w
        else:
            line = candidate
    if line:
        lines.append(line.rstrip())

    lines = [l for l in lines if l.strip()]
    if not lines:
        return [body]
    return lines

def wrap_text_line(text, max_len=58):
    """If a translated 401 line is too long, split into multiple lines. Returns list."""
    if not text or not isinstance(text, str):
        return [text]
    # If the line already contains multiple \n line breaks, it's preformatted; don't break it.
    if text.count('\\n') >= 2:
        return [text]
    if visible_len(text) <= max_len:
        return [text]

    # Handle name prefix: "Name:\nDialogue"
    m = re.match(r'^([^\\:\n]{1,40}:\\n)(.*)$', text, re.DOTALL)
    if m:
        prefix = m.group(1)
        body = m.group(2)
        wrapped_body = wrap_plain_body(body, max_len)
        result = [prefix + wrapped_body[0]]
        for rest in wrapped_body[1:]:
            result.append(rest)
        return result

    # Handle narrator lines starting with \n
    m2 = re.match(r'^(\\n)(.*)$', text, re.DOTALL)
    if m2:
        prefix = m2.group(1)
        body = m2.group(2)
        wrapped_body = wrap_plain_body(body, max_len)
        result = [prefix + wrapped_body[0]]
        for rest in wrapped_body[1:]:
            result.append(prefix + rest)
        return result

    return wrap_plain_body(text, max_len)

def translate_script_string(val):
    """Translate a JS string literal value like '"Hello"' or "'Hello'"."""
    if not isinstance(val, str) or not val:
        return val
    # common forms: "text" or 'text' (the value itself includes quotes)
    m = re.match(r'^(\s*")(.+)("\s*)$', val, re.DOTALL)
    if m:
        inner = m.group(2)
        # unescape basic JS escapes for translation, but keep it simple
        translated = translate_text(inner)
        return m.group(1) + translated + m.group(3)
    m = re.match(r"^(\s*')(.+)('\s*)$", val, re.DOTALL)
    if m:
        inner = m.group(2)
        translated = translate_text(inner)
        return m.group(1) + translated + m.group(3)
    # Sometimes it's a bare string or expression; only translate if it looks like plain text
    if re.search(r'[A-Za-z]{3,}', val) and not re.search(r'[(){}\[\]=<>!&|+\-*/]', val):
        return translate_text(val)
    return val


def translate_plugin_command(cmd_str):
    """Translate visible text in known plugin commands."""
    if not isinstance(cmd_str, str) or not cmd_str:
        return cmd_str

    # D_TEXT <text> <size>  OR D_TEXT <text>
    m = re.match(r'^(D_TEXT\s+)(.*)$', cmd_str, re.DOTALL)
    if m:
        prefix = m.group(1)
        rest = m.group(2)
        # last token might be font size (number) - keep it
        mm = re.match(r'^(.*?)(\s+\d+)\s*$', rest)
        if mm:
            text_part = mm.group(1)
            suffix = mm.group(2)
            return prefix + translate_text(text_part) + suffix
        return prefix + translate_text(rest)

    # ShowInfo <text>
    m = re.match(r'^(ShowInfo\s+)(.*)$', cmd_str, re.DOTALL)
    if m:
        return m.group(1) + translate_text(m.group(2))

    # addLog <text/var> - skip (usually \v[n])
    return cmd_str


def translate_event_command(cmd):
    code = cmd.get('code')
    params = cmd.get('parameters', [])

    # 401 - Show Text line
    if code == 401 and len(params) >= 1 and isinstance(params[0], str):
        translated = translate_text_line_preserve_name(params[0])
        params[0] = translated

    # 102 - Show Choices
    elif code == 102 and len(params) >= 1 and isinstance(params[0], list):
        params[0] = [translate_text(choice) if isinstance(choice, str) else choice for choice in params[0]]

    # 402 - When [Choice]
    elif code == 402 and len(params) >= 2 and isinstance(params[1], str):
        params[1] = translate_text(params[1])

    # 405 - Scrolling text line
    elif code == 405 and len(params) >= 1 and isinstance(params[0], str):
        params[0] = translate_text(params[0])

    # 122 - Control Variables: operand 4 = script (can contain display strings)
    elif code == 122 and len(params) >= 5 and params[3] == 4 and isinstance(params[4], str):
        val = params[4]
        # only translate if it contains readable text (not pure code)
        if re.search(r'[A-Za-z]{3,}', val):
            params[4] = translate_script_string(val)

    # 356 - Plugin Command (D_TEXT, ShowInfo, etc.)
    elif code == 356 and len(params) >= 1 and isinstance(params[0], str):
        params[0] = translate_plugin_command(params[0])

    # 111 - Conditional Branch (script type 12 may compare string values)
    elif code == 111 and len(params) >= 2 and params[0] == 12 and isinstance(params[1], str):
        script = params[1]
        # Translate quoted string literals inside script comparisons to stay consistent
        def _repl_strlit(m):
            quote = m.group(1)
            inner = m.group(2)
            if re.search(r'[A-Za-z]{3,}', inner):
                return quote + translate_text(inner) + quote
            return m.group(0)
        params[1] = re.sub(r"(['\"])([A-Za-z][A-Za-z0-9 !?,.'-]{2,})\1", _repl_strlit, script)

    # 320 - Change Actor Name
    elif code == 320 and len(params) >= 2 and isinstance(params[1], str):
        params[1] = translate_name(params[1]) if params[1].strip() in NAME_MAP else translate_text(params[1])

    # 324 - Change Actor Nickname
    elif code == 324 and len(params) >= 2 and isinstance(params[1], str):
        if params[1].strip():
            params[1] = translate_text(params[1])

    # 325 - Change Actor Profile
    elif code == 325 and len(params) >= 2 and isinstance(params[1], str):
        if params[1].strip():
            params[1] = translate_text(params[1])

    # 108/408 comments - skip (not player-visible)
    # 355/655 script - skip
    # 356 plugin command - skip (risky)

    cmd['parameters'] = params
    return cmd

def translate_event_list(list_):
    new_list = []
    for cmd in list_:
        translate_event_command(cmd)
        code = cmd.get('code')
        params = cmd.get('parameters', [])
        # Wrap long 401/405 lines into multiple commands
        if code in (401, 405) and len(params) >= 1 and isinstance(params[0], str):
            wrapped = wrap_text_line(params[0], max_len=58)
            if len(wrapped) <= 1:
                new_list.append(cmd)
            else:
                for i, line in enumerate(wrapped):
                    new_cmd = dict(cmd)
                    new_cmd['parameters'] = list(params)
                    new_cmd['parameters'][0] = line
                    new_list.append(new_cmd)
        else:
            new_list.append(cmd)
    # replace contents in place
    list_[:] = new_list
    return list_

def translate_map(data):
    if not isinstance(data, dict):
        return data
    # displayName
    if data.get('displayName'):
        data['displayName'] = translate_text(data['displayName'])
    # note - skip (dev)
    # events
    events = data.get('events', [])
    if isinstance(events, list):
        for ev in events:
            if not isinstance(ev, dict):
                continue
            # event name - not player visible, skip
            pages = ev.get('pages', [])
            if not isinstance(pages, list):
                continue
            for page in pages:
                if not isinstance(page, dict):
                    continue
                if 'list' in page:
                    translate_event_list(page['list'])
    return data

def translate_common_events(data):
    if not isinstance(data, list):
        return data
    for ev in data:
        if not isinstance(ev, dict):
            continue
        if 'list' in ev:
            translate_event_list(ev['list'])
    return data

def translate_actors(data):
    for actor in data:
        if actor is None:
            continue
        if actor.get('name'):
            actor['name'] = translate_name(actor['name'])
        if actor.get('nickname'):
            actor['nickname'] = translate_text(actor['nickname']) if actor['nickname'] else actor['nickname']
        if actor.get('profile'):
            actor['profile'] = translate_text(actor['profile']) if actor['profile'] else actor['profile']
        # note - skip
    return data

def translate_items_like(data, fields=('name','description','message1','message2','message3','message4','note')):
    # note usually not player-visible but sometimes used by plugins; be cautious
    for obj in data:
        if obj is None:
            continue
        for f in ('name', 'description'):
            if obj.get(f):
                obj[f] = translate_text(obj[f])
        # message fields (items/skills)
        for f in ('message1','message2','message3','message4'):
            if obj.get(f):
                obj[f] = translate_text(obj[f])
    return data

def translate_classes(data):
    for obj in data:
        if obj is None:
            continue
        if obj.get('name'):
            obj['name'] = translate_text(obj['name'])
    return data

def translate_enemies(data):
    for obj in data:
        if obj is None:
            continue
        if obj.get('name'):
            obj['name'] = translate_name(obj['name']) if obj['name'] in NAME_MAP else translate_text(obj['name'])
    return data

def translate_states(data):
    for obj in data:
        if obj is None:
            continue
        for f in ('name','message1','message2','message3','message4'):
            if obj.get(f):
                obj[f] = translate_text(obj[f])
    return data

def translate_map_infos(data):
    for obj in data:
        if obj is None:
            continue
        if obj.get('name'):
            obj['name'] = translate_text(obj['name'])
    return data

def translate_troops(data):
    for obj in data:
        if obj is None:
            continue
        if obj.get('name'):
            # troop names not shown to player usually, but translate if meaningful
            pass
        # pages have event lists
        for page in obj.get('pages', []):
            if 'list' in page:
                translate_event_list(page['list'])
    return data

def translate_system(data):
    # locale
    data['locale'] = 'pt_BR'
    # gameTitle
    if data.get('gameTitle'):
        # keep Succumate name but mark PT-BR
        gt = data['gameTitle']
        # "Succumate v1.00" -> "Succumate v1.04.06 PT-BR" (match app version feel)
        data['gameTitle'] = 'Succumate v1.04.06 PT-BR'

    # currency
    # keep Yen as is or translate; "Yen" is fine in pt-br context too
    # data['currencyUnit'] = 'Yen'

    # elements
    if data.get('elements'):
        data['elements'] = ELEMENTS_PT[:len(data['elements'])] if len(data['elements']) <= len(ELEMENTS_PT) else [translate_text(e) if e else e for e in data['elements']]

    # skillTypes
    if data.get('skillTypes'):
        st = data['skillTypes']
        if len(st) == len(SKILL_TYPES_PT):
            data['skillTypes'] = SKILL_TYPES_PT
        else:
            data['skillTypes'] = [translate_text(x) if x else x for x in st]

    # equipTypes
    if data.get('equipTypes'):
        et = data['equipTypes']
        if len(et) == len(EQUIP_TYPES_PT):
            data['equipTypes'] = EQUIP_TYPES_PT
        else:
            data['equipTypes'] = [translate_text(x) if x else x for x in et]

    # armorTypes
    if data.get('armorTypes'):
        at = data['armorTypes']
        if len(at) == len(ARMOR_TYPES_PT):
            data['armorTypes'] = ARMOR_TYPES_PT
        else:
            data['armorTypes'] = [translate_text(x) if x else x for x in at]

    # weaponTypes
    if data.get('weaponTypes'):
        wt = data['weaponTypes']
        if len(wt) == len(WEAPON_TYPES_PT):
            data['weaponTypes'] = WEAPON_TYPES_PT
        else:
            data['weaponTypes'] = [translate_text(x) if x else x for x in wt]

    # terms
    terms = data.get('terms', {})

    # basic
    basic = terms.get('basic', [])
    basic_pt = ["Nível", "Nv", "PV", "Nutrição", "PM", "Sonolência", "PT", "Energia", "Experiência", "EXP"]
    if len(basic) == len(basic_pt):
        terms['basic'] = basic_pt
    else:
        terms['basic'] = [GLOSSARY.get(x, translate_text(x)) if x else x for x in basic]

    # commands
    commands = terms.get('commands', [])
    commands_pt = ["Lutar", "Fugir", "Atacar", "Defender", "Itens", "Habilidades", "Equipar", "Status", "Formação", "Salvar", "Encerrar", "Opções", "Arma", "Armadura", "Itens-Chave", "Equipamento", "Otimizar", "Limpar", "Novo Jogo", "Continuar", None, "Tela Inicial", "Cancelar", None, "Comprar", "Vender"]
    if len(commands) == len(commands_pt):
        terms['commands'] = commands_pt
    else:
        new_cmds = []
        for x in commands:
            if x is None:
                new_cmds.append(None)
            else:
                new_cmds.append(GLOSSARY.get(x, translate_text(x)))
        terms['commands'] = new_cmds

    # params
    params = terms.get('params', [])
    params_pt = ["PV Máx.", "PM Máx.", "Coragem", "Charme", "Atq. M.", "Def. M.", "Agilidade", "Sorte", "Acerto", "Evasão"]
    if len(params) == len(params_pt):
        terms['params'] = params_pt
    else:
        terms['params'] = [GLOSSARY.get(x, translate_text(x)) if x else x for x in params]

    # messages
    messages = terms.get('messages', {})
    new_messages = {}
    for k, v in messages.items():
        if k in JA_MESSAGES:
            new_messages[k] = JA_MESSAGES[k]
        elif isinstance(v, str):
            # If it's Japanese, try to translate with special handling
            if re.search(r'[\u3040-\u30ff\u3400-\u9fff]', v):
                # fallback: try translator
                new_messages[k] = translate_text(v)
            else:
                # English - translate
                new_messages[k] = translate_text(v)
        else:
            new_messages[k] = v
    terms['messages'] = new_messages

    data['terms'] = terms

    # switches/variables - DO NOT translate (internal, referenced by plugins by index mostly but some by name)
    # translating could be confusing but not breaking since RPG Maker uses indices;
    # however "translate everything" was requested. Better leave as-is to be safe.
    # But let's at least not touch them.

    # armorTypes names visible in equip screen - already handled
    # skillTypes visible in skill menu - already handled

    return data

# -------------------------
# Android strings.xml
# -------------------------

def translate_android_strings(decoded_dir):
    """Translate app_name and other app-specific strings in Android resources."""
    res = Path(decoded_dir) / "res"
    if not res.exists():
        return
    # Update values/strings.xml (default)
    strings_path = res / "values" / "strings.xml"
    if strings_path.exists():
        text = strings_path.read_text(encoding='utf-8')
        # Replace app_name
        text = re.sub(
            r'(<string name="app_name">)(.*?)(</string>)',
            r'\1Succumate 1.04.06 PT-BR\3',
            text, flags=re.DOTALL
        )
        strings_path.write_text(text, encoding='utf-8')
        print(f"  Updated {strings_path}")

    # Also update pt-rBR / pt values if they exist (they are framework strings, leave them)
    # but make sure our app_name is present in pt-rBR
    ptbr = res / "values-pt-rBR" / "strings.xml"
    if ptbr.exists():
        text = ptbr.read_text(encoding='utf-8')
        if 'name="app_name"' not in text:
            # add app_name
            text = text.replace('</resources>', '    <string name="app_name">Succumate 1.04.06 PT-BR</string>\n</resources>')
            ptbr.write_text(text, encoding='utf-8')
            print(f"  Updated {ptbr}")

# -------------------------
# HTML
# -------------------------

def translate_html(decoded_dir):
    index = Path(decoded_dir) / "assets" / "www" / "index.html"
    if index.exists():
        text = index.read_text(encoding='utf-8', errors='ignore')
        # translate title
        text = re.sub(r'<title>.*?</title>', '<title>Succumate</title>', text, flags=re.DOTALL|re.IGNORECASE)
        index.write_text(text, encoding='utf-8')
        print(f"  Updated {index}")

# -------------------------
# JS - targeted replacements only (safe)
# -------------------------

# Only safe, unambiguous UI strings in engine files.
# DO NOT replace short generic words like Save/Load/Cancel/Yes/No/Options/File
# because plugins may use them as internal identifiers.
JS_SAFE_REPLACEMENTS_RPG_MANAGERS = {
    'This game needs a browser that supports HTML5.': 'Este jogo precisa de um navegador com suporte a HTML5.',
    'Your browser does not support WebGL.': 'Seu navegador não suporta WebGL.',
    'Your browser does not support Web Audio API.': 'Seu navegador não suporta a API de Web Audio.',
    'Your browser does not support MP3 audio codec.': 'Seu navegador não suporta o codec de áudio MP3.',
    'Your browser does not support Ogg Vorbis audio codec.': 'Seu navegador não suporta o codec de áudio Ogg Vorbis.',
    'Failed to load: ': 'Falha ao carregar: ',
    'Now Loading': 'Carregando',
    'Loading Error': 'Erro ao Carregar',
    'Average FPS': 'FPS Médio',
}

def translate_js_targeted(decoded_dir):
    """Apply safe targeted string replacements in JS files (engine only)."""
    www = Path(decoded_dir) / "assets" / "www"
    if not www.exists():
        return
    # Only touch rpg_managers.js for known-safe messages
    targets = [
        (www / 'js' / 'rpg_managers.js', JS_SAFE_REPLACEMENTS_RPG_MANAGERS),
    ]
    changed = 0
    for js, replacements in targets:
        if not js.exists():
            continue
        try:
            text = js.read_text(encoding='utf-8', errors='ignore')
        except Exception:
            continue
        orig = text
        for en, pt in replacements.items():
            for q in ["'", '"', '`']:
                text = text.replace(q + en + q, q + pt + q)
        if text != orig:
            js.write_text(text, encoding='utf-8')
            changed += 1
            print(f"  JS updated: {js.relative_to(decoded_dir)}")
    print(f"  JS files updated: {changed}")

# -------------------------
# Plugins.js - translate visible parameter text
# -------------------------

def translate_plugins_js(decoded_dir):
    """Translate known visible plugin parameter strings in plugins.js."""
    plugins_path = Path(decoded_dir) / "assets" / "www" / "js" / "plugins.js"
    if not plugins_path.exists():
        return
    try:
        text = plugins_path.read_text(encoding='utf-8', errors='ignore')
    except Exception:
        return
    orig = text

    # Targeted replacements (exact string matches in the raw file)
    replacements = {
        '"Get Gold Text":"\\\\C[24]Obtained \\\\I[_icon]_num\\\\C[14] \\\\G\\\\C[0]!"':
            '"Get Gold Text":"\\\\C[24]Obteve \\\\I[_icon]_num\\\\C[14] \\\\G\\\\C[0]!"',
        '"Lost Gold Text":"\\\\C[2]Lost \\\\I[_icon]_num \\\\C[14]\\\\G\\\\C[0]..."':
            '"Lost Gold Text":"\\\\C[2]Perdeu \\\\I[_icon]_num \\\\C[14]\\\\G\\\\C[0]..."',
        '"Get Item Text":"\\\\C[24]Obtained \\\\I[_icon]_name\\\\C[24]! \\\\n\\\\C[6]_desc1"':
            '"Get Item Text":"\\\\C[24]Obteve \\\\I[_icon]_name\\\\C[24]! \\\\n\\\\C[6]_desc1"',
        '"Lost Item Text":"\\\\C[2]Lost a \\\\I[_icon]_name \\\\C[2]... \\\\n\\\\C[6]_desc1"':
            '"Lost Item Text":"\\\\C[2]Perdeu \\\\I[_icon]_name \\\\C[2]... \\\\n\\\\C[6]_desc1"',
        '"Get Item Text Num":"\\\\I[_icon]_name を\\\\C[14]_num個\\\\C[24]手に入れた！\\\\n\\\\C[6]_desc1"':
            '"Get Item Text Num":"\\\\C[24]Obteve \\\\I[_icon]_name x\\\\C[14]_num\\\\C[24]!\\\\n\\\\C[6]_desc1"',
        '"Lost Item Text Num":"「\\\\I[_icon]_name」を\\\\C[14]_num個\\\\C[2]失った・・・\\\\n\\\\C[6]_desc1"':
            '"Lost Item Text Num":"\\\\C[2]Perdeu \\\\I[_icon]_name x\\\\C[14]_num\\\\C[2]...\\\\n\\\\C[6]_desc1"',
        '"Get Skill Text":"\\\\C[24]You learned the \\\\I[_icon]_name \\\\C[24]skill!\\\\n\\\\C[6]_desc1"':
            '"Get Skill Text":"\\\\C[24]Aprendeu a habilidade \\\\I[_icon]_name\\\\C[24]!\\\\n\\\\C[6]_desc1"',
        '"Lost Skill Text":"\\\\C[24]You forgot the \\\\I[_icon]_name \\\\C[24]skill!\\\\n\\\\C[6]_desc1"':
            '"Lost Skill Text":"\\\\C[24]Esqueceu a habilidade \\\\I[_icon]_name\\\\C[24]!\\\\n\\\\C[6]_desc1"',
        '"Exp Up Text":"_actorは\\\\C[14]_numポイント\\\\C[0]の\\\\C[4]_name\\\\C[0]を\\\\C[24]得た！"':
            '"Exp Up Text":"_actor ganhou \\\\C[14]_num\\\\C[0] de \\\\C[4]_name\\\\C[0]!"',
        '"Exp Down Text":"_actorは\\\\C[14]_numポイント\\\\C[0]の\\\\C[4]_name\\\\C[0]を\\\\C[2]失った・・・"':
            '"Exp Down Text":"_actor perdeu \\\\C[14]_num\\\\C[0] de \\\\C[4]_name\\\\C[0]..."',
        '"Lv Up Text":"_actor went up by \\\\C[24]1 \\\\C[4]_name\\\\C[0]!"':
            '"Lv Up Text":"_actor subiu 1 \\\\C[4]_name\\\\C[0]!"',
        '"Lv Down Text":"_actor went down by \\\\C[24]1 \\\\C[4]_name\\\\C[0]!"':
            '"Lv Down Text":"_actor perdeu 1 \\\\C[4]_name\\\\C[0]!"',
        '"Param Up Text":"Your \\\\C[4]_name\\\\C[0] \\\\C[24]went up by \\\\C[14]_num\\\\C[24]!"':
            '"Param Up Text":"Seu \\\\C[4]_name\\\\C[0] \\\\C[24]aumentou em \\\\C[14]_num\\\\C[24]!"',
        '"Param Down Text":"Your \\\\C[4]_name\\\\C[0] went down by \\\\C[14]_numポイント\\\\C[2]..."':
            '"Param Down Text":"Seu \\\\C[4]_name\\\\C[0] diminuiu em \\\\C[14]_num\\\\C[2]..."',
        '"Abp Up Text":"_actorは\\\\C[14]_numポイント\\\\C[0]の\\\\C[4]_name\\\\C[0]を\\\\C[24]得た！"':
            '"Abp Up Text":"_actor ganhou \\\\C[14]_num\\\\C[0] de \\\\C[4]_name\\\\C[0]!"',
        '"Abp Down Text":"_actorは\\\\C[14]_numポイント\\\\C[0]の\\\\C[4]_name\\\\C[0]を\\\\C[2]失った・・・"':
            '"Abp Down Text":"_actor perdeu \\\\C[14]_num\\\\C[0] de \\\\C[4]_name\\\\C[0]..."',
        '"Class Lv Up Text":"_actor\'s \\\\C[4]_classの_name\\\\C[0] went up by \\\\C[14]1\\\\C[0]!"':
            '"Class Lv Up Text":"_name de \\\\C[4]_class\\\\C[0] de _actor subiu \\\\C[14]1\\\\C[0]!"',
        '"Class Lv Down Text":"_actor\'s \\\\C[4]_classの_name\\\\C[0] went down by \\\\C[14]1\\\\C[0]!"':
            '"Class Lv Down Text":"_name de \\\\C[4]_class\\\\C[0] de _actor desceu \\\\C[14]1\\\\C[0]!"',
        '"Formation Lv Up Text":"\\\\C[4]_nameの熟練度\\\\C[0]が\\\\C[14]_numポイント\\\\C[24]上がった！"':
            '"Formation Lv Up Text":"Proficiência de \\\\C[4]_name\\\\C[0] subiu \\\\C[14]_num\\\\C[24]!"',
        '"Formation Lv Max Text":"\\\\C[4]_name\\\\C[0]を\\\\C[14]マスターした！"':
            '"Formation Lv Max Text":"\\\\C[4]_name\\\\C[0] foi \\\\C[14]dominada\\\\C[0]!"',
        '"labelAName":"           Day:"':
            '"labelAName":"           Dia:"',
        '"labelBName":"           Time:"':
            '"labelBName":"           Hora:"',
        '"Command Name":"Monitor FPS Sync"':
            '"Command Name":"Monitorar Sincr. FPS"',
        '"Cancel Button Text":"Cancel"':
            '"Cancel Button Text":"Cancelar"',
    }

    count = 0
    for old, new in replacements.items():
        if old in text:
            text = text.replace(old, new)
            count += 1
        else:
            print(f"  WARN plugins.js not found: {old[:80]}")

    if text != orig:
        plugins_path.write_text(text, encoding='utf-8')
    print(f"  plugins.js: {count} targeted replacements applied")

# -------------------------
# Main
# -------------------------

def apply_bugfixes(decoded_dir):
    """Apply known bugfixes to game JS."""
    www = Path(decoded_dir) / "assets" / "www"
    # Fix MPP_ChoiceEX processCancel crash when cancel type is -1/-2
    p = www / "js" / "plugins" / "MPP_ChoiceEX.js"
    if p.exists():
        text = p.read_text(encoding='utf-8', errors='ignore')
        old = """Window_ChoiceList.prototype.processCancel = function() {
    var type = $gameMessage.choiceCancelType();
    var results = $gameMessage._choiceResults;
    var index = results.indexOf(results[type]);
    if (this.isCancelEnabled() && index !== type && !this.isCommandEnabled(index)) {
        this.playBuzzerSound();
    } else {
        var _super = Alias.WiChLi_processCancel || Window_Command.prototype.processCancel;
        _super.apply(this, arguments);
    }
};"""
        new = """Window_ChoiceList.prototype.processCancel = function() {
    var type = $gameMessage.choiceCancelType();
    var results = $gameMessage._choiceResults;
    var index = (type >= 0 && results && type < results.length) ? results.indexOf(results[type]) : -1;
    if (this.isCancelEnabled() && index >= 0 && !this.isCommandEnabled(index)) {
        this.playBuzzerSound();
    } else {
        var _super = Alias.WiChLi_processCancel || Window_Command.prototype.processCancel;
        _super.apply(this, arguments);
    }
};"""
        if old in text:
            p.write_text(text.replace(old, new), encoding='utf-8')
            print("  BUGFIX: MPP_ChoiceEX.js processCancel guard applied")
        elif "type >= 0 && results && type < results.length" in text:
            print("  BUGFIX: MPP_ChoiceEX.js already patched")
        else:
            print("  BUGFIX: MPP_ChoiceEX.js pattern not found (skipped)")


def process_all(decoded_dir, only, save=True, skip_js=False):
    """Process all translatable files. If save=False, modifies in-memory only (for collection pass)."""
    def should(name):
        return (not only) or (name in only)

    data_dir = Path(decoded_dir) / "assets" / "www" / "data"

    def load_json(p):
        return json.loads(p.read_text(encoding='utf-8'))

    def save_json(p, d):
        if save:
            p.write_text(json.dumps(d, ensure_ascii=False, separators=(',',':')), encoding='utf-8')

    # System
    if should('system'):
        p = data_dir / 'System.json'
        if p.exists():
            print('  System.json...')
            d = load_json(p)
            d = translate_system(d)
            save_json(p, d)

    # Actors
    if should('actors'):
        p = data_dir / 'Actors.json'
        if p.exists():
            print('  Actors.json...')
            d = load_json(p)
            d = translate_actors(d)
            save_json(p, d)

    # Classes
    if should('classes'):
        p = data_dir / 'Classes.json'
        if p.exists():
            print('  Classes.json...')
            d = load_json(p)
            d = translate_classes(d)
            save_json(p, d)

    # Items
    if should('items'):
        p = data_dir / 'Items.json'
        if p.exists():
            print('  Items.json...')
            d = load_json(p)
            d = translate_items_like(d)
            save_json(p, d)

    # Skills
    if should('skills'):
        p = data_dir / 'Skills.json'
        if p.exists():
            print('  Skills.json...')
            d = load_json(p)
            d = translate_items_like(d)
            save_json(p, d)

    # Weapons
    if should('weapons'):
        p = data_dir / 'Weapons.json'
        if p.exists():
            print('  Weapons.json...')
            d = load_json(p)
            d = translate_items_like(d)
            save_json(p, d)

    # Armors
    if should('armors'):
        p = data_dir / 'Armors.json'
        if p.exists():
            print('  Armors.json...')
            d = load_json(p)
            d = translate_items_like(d)
            save_json(p, d)

    # Enemies
    if should('enemies'):
        p = data_dir / 'Enemies.json'
        if p.exists():
            print('  Enemies.json...')
            d = load_json(p)
            d = translate_enemies(d)
            save_json(p, d)

    # States
    if should('states'):
        p = data_dir / 'States.json'
        if p.exists():
            print('  States.json...')
            d = load_json(p)
            d = translate_states(d)
            save_json(p, d)

    # MapInfos
    if should('mapinfos'):
        p = data_dir / 'MapInfos.json'
        if p.exists():
            print('  MapInfos.json...')
            d = load_json(p)
            d = translate_map_infos(d)
            save_json(p, d)

    # Troops
    if should('troops'):
        p = data_dir / 'Troops.json'
        if p.exists():
            print('  Troops.json...')
            d = load_json(p)
            d = translate_troops(d)
            save_json(p, d)

    # CommonEvents
    if should('common'):
        p = data_dir / 'CommonEvents.json'
        if p.exists():
            print('  CommonEvents.json...')
            d = load_json(p)
            d = translate_common_events(d)
            save_json(p, d)

    # Maps
    if should('maps'):
        map_files = sorted(data_dir.glob('Map*.json'))
        map_files = [m for m in map_files if m.name != 'MapInfos.json']
        total = len(map_files)
        for i, p in enumerate(map_files, 1):
            if i % 20 == 0 or i == 1 or i == total:
                print(f'  {p.name} ({i}/{total})...')
            try:
                d = load_json(p)
                d = translate_map(d)
                save_json(p, d)
            except Exception as e:
                print(f'  ERROR {p.name}: {e}', file=sys.stderr)

    # Android strings (safe to always apply)
    if should('android') and save:
        print('  Android strings...')
        translate_android_strings(decoded_dir)

    # HTML
    if should('html') and save:
        print('  HTML...')
        translate_html(decoded_dir)

    # JS targeted
    if should('js') and not skip_js and save:
        print('  JS targeted...')
        translate_js_targeted(decoded_dir)
        translate_plugins_js(decoded_dir)

    # Bugfixes (always apply when saving)
    if save:
        print('  Applying bugfixes...')
        apply_bugfixes(decoded_dir)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('decoded_dir', help='Path to decoded apktool directory')
    ap.add_argument('--engine', default='argos', choices=['argos','google','none'])
    ap.add_argument('--skip-js', action='store_true')
    ap.add_argument('--only', default='', help='Comma-separated list: system,actors,items,skills,weapons,armors,classes,enemies,states,mapinfos,troops,maps,common,android,html,js')
    ap.add_argument('--no-batch', action='store_true', help='Disable batch pre-translation pass')
    args = ap.parse_args()

    decoded = args.decoded_dir
    only = set(x.strip() for x in args.only.split(',') if x.strip())

    if args.engine != 'none':
        init_translator(args.engine)

    # For google engine, do a collect pass then batch-translate, then apply pass.
    if args.engine == 'google' and not args.no_batch:
        global _collect_mode
        print('=== PASS 1: collecting strings ===')
        _collect_mode = True
        process_all(decoded, only, save=False, skip_js=args.skip_js)
        _collect_mode = False
        print(f'=== Collected {len(_collected)} strings ===')
        print('=== PASS 2: batch translating ===')
        batch_translate_collected(batch_size=20)
        print('=== PASS 3: applying translations ===')
        process_all(decoded, only, save=True, skip_js=args.skip_js)
    else:
        print('=== Translating (direct) ===')
        process_all(decoded, only, save=True, skip_js=args.skip_js)

    print('ALL DONE')

if __name__ == '__main__':
    main()
