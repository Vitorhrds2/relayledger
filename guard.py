"""Conservative phrase gate for independently verified replies only."""
import re
import unicodedata

def plain(s):
    return ' '.join(re.findall('[a-z]+',unicodedata.normalize('NFKD',s.casefold()).encode('ascii','ignore').decode()))

# Process clauses separately. An explicit objection in any clause takes precedence.
NEGATED=re.compile(r"\b(?:(?:do not|don t|dont|never) (?:unsubscribe|remove|opt|stop)|(?:how (?:do|can|would)|can|could) (?:i|we|you) (?:opt|unsubscribe|remove a user))\b")
BLOCK=re.compile(r"""\b(?:
 unsubscribe|opt\s?(?:(?:me|us)\s)?out|not\sinterested|
 (?:remove|delete|erase)\s(?:me|us|(?:my|our)\s(?:details|contacts?|address|data|e\s?mail|number))|
 take\s(?:me|us)\soff\s(?:the|your|this|all)|
 (?:do\snot|don\st|dont|never)\s(?:contact|reach\sout|e\s?mail|message|call|send|write\sto|text)|
 refrain\sfrom\s(?:contacting|messaging|emailing)|leave\s(?:me|us)\salone|
 no\smore\s(?:e\s?mails?|messages?|calls?)|
 stop\s(?:sending|emailing|messaging|calling|contacting|writing|these\s(?:emails|messages))|
 nao\s(?:(?:me|nos)\s)?(?:mande|mandem|envie|enviem|entre|entrem|quero\s(?:mais\s)?receber|tenho\sinteresse)|
 (?:me\s)?(?:retire|remova|tire|exclua)\s(?:meu|me|da\slista|nosso)|
 (?:pare|parem)\sde\s(?:enviar|mandar|ligar)|descadastrar|
 no\s(?:me\s(?:contacten?|escriban?|llamen?)|quiero\srecibir)|darme\sde\sbaja
 )\b""", re.X)
UNCERTAIN=re.compile(r'\b(stop|optout|opt|unsubscribe|remove|delete|erase|cancel|dont|don|no|not|never|cannot|won|t|nao|pare|mais|baja|leave|refrain)\b')

# A request may include a price or meeting keyword as well as a withdrawal.
# Split on sentence boundaries first, so qualifiers stay local to their clause.
REMOVAL = re.compile(r"""\b(?:
 take\s(?:my|our)\s(?:e\s?mail\s)?(?:addresses|address|e\s?mails?|names?)\soff\s(?:(?:this|your|the|all)\s)?(?:mailing\s|contact\s)?lists?|
 cease\s(?:all\s|further\s)*(?:communications?|contact|messaging|e\s?mails?)|
 (?:retirem?|removam?|excluam?|tirem?|excluir|retirar|remover)\s(?:meu|nosso)\s(?:contato|e\s?mail|nome|endereco|numero)|
 (?:me\s|nos\s)?descadastrem?(?:\sme)?|
 deixem?\sde\s(?:(?:me|nos)\s)?(?:enviar|mandar|ligar|escrever)|
 no\s(?:me|nos)\svuelvan?\sa\s(?:escribir|llamar|contactar)|
 (?:eliminad|elimina|elimine|eliminen|borrar|borre|borren)\s(?:mi|nuestro)\s(?:correo|direccion|contacto|nombre)
 )\b""", re.X)
CONTEXT = re.compile(r"\b(?:how|why|whether|if|will you|would i|should i|do not|don t|dont|never|nao|no (?:me )?(?:elimin\w*|borr\w*)|como|se|si|wrote|said|asked)\b")
POSSIBLE = re.compile(r"\b(?:cease|descadastr\w*|exclu\w+|retir\w+|remov\w+|elimin\w+|borr\w+|take .{1,42} off)\b")

def consent_gate(text):
    uncertain=False
    # Excluding a single activity is not necessarily an opt-out from outreach.
    scope=re.compile(r'\b(?:opt out of|take (?:me|us) off|remove (?:me|us) from) (?:the |your |this )?(?:meeting|call|demo|trial|session|project|calendar|agenda)\b')
    for piece in re.split(r'[.;!?\n]+',text):
        part=plain(piece.replace('’',"'"))
        if REMOVAL.search(part):
            if CONTEXT.search(part) or any(q in piece for q in ('"', '“', '”')):
                uncertain=True
                continue
            return 'stop'
        if NEGATED.search(part) or scope.search(part):
            uncertain=True
        elif BLOCK.search(part) or re.fullmatch(r'(?:please )?stop(?: now| please)?',part):
            return 'stop'
        elif UNCERTAIN.search(part) or POSSIBLE.search(part):
            uncertain=True
    return 'review' if uncertain else None
