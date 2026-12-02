LOG = []
def showerror(t, m, **kw): LOG.append(("error", t, m))
def showwarning(t, m, **kw): LOG.append(("warn", t, m))
def showinfo(t, m, **kw): LOG.append(("info", t, m))
ANSWER = {"yesno": True}
def askyesno(t, m, **kw): LOG.append(("ask", t, m)); return ANSWER["yesno"]
