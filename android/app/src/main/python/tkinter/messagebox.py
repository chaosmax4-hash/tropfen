"""tkinter.messagebox für Android/WebView (tkweb)."""
from tkweb.dialogs import (showinfo, showwarning, showerror, askquestion, askyesno, askokcancel, askyesnocancel,
                           askretrycancel, OK, CANCEL, YES, NO, RETRY, IGNORE, ABORT)  # noqa: F401
ERROR, INFO, QUESTION, WARNING = "error", "info", "question", "warning"
ABORTRETRYIGNORE, OKCANCEL, RETRYCANCEL, YESNO, YESNOCANCEL = "abortretryignore", "okcancel", "retrycancel", "yesno", "yesnocancel"


class Message:
    def __init__(self, master=None, **options):
        self.options = options

    def show(self, **options):
        o = {**self.options, **options}
        return showinfo(o.get("title"), o.get("message"), **{k: v for k, v in o.items() if k not in ("title", "message")})
