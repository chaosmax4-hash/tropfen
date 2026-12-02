ANSWER = {"int": None}
LOG = []
def askinteger(title, prompt, **kw): LOG.append((title, prompt, kw)); return ANSWER["int"]
