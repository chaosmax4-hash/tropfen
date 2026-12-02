NEXT = {"save": None, "open": None, "opens": None, "dir": None}
def asksaveasfilename(**kw): return NEXT["save"]
def askopenfilename(**kw): return NEXT["open"]
def askopenfilenames(**kw):
    if NEXT.get("opens"): return tuple(NEXT["opens"])
    return (NEXT["open"],) if NEXT["open"] else ()
def askdirectory(**kw): return NEXT["dir"]
