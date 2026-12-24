/* Tropfen.app/Contents/MacOS/Tropfen (3.9.7): startet Tropfen mit dem mitgebrachten Python – im selben Prozess. So gehören Fenster, Symbol,
   Name und die Erlaubnis fürs Mikrofon zu „Tropfen“ und nicht zu irgendeinem „python3.13“.
   Übersetzt wird auf dem eigenen PC mit „zig cc“ (packaging/pakete.py mac), ein Mac ist dafür nicht nötig.

   Aufbau der App:   Contents/MacOS/Tropfen            dieses Programm
                     Contents/Resources/python/lib     Python 3.13 mit Tk (python-build-standalone) und die Pakete
                     Contents/Resources/app            Tropfen selbst, Start mit start.py                                              */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <mach-o/dyld.h>
#include <limits.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv)
{
    char roh[PATH_MAX], ich[PATH_MAX], heim[PATH_MAX + 64], start[PATH_MAX + 64];
    uint32_t n = sizeof roh;
    if (_NSGetExecutablePath(roh, &n) != 0 || !realpath(roh, ich)) { fputs("Tropfen: eigener Ordner nicht gefunden\n", stderr); return 70; }
    char inhalt[PATH_MAX];                                         /* …/Tropfen.app/Contents */
    strcpy(inhalt, ich);
    for (int i = 0; i < 2; i++) { char *s = strrchr(inhalt, '/'); if (!s) return 70; *s = 0; }
    snprintf(heim, sizeof heim, "%s/Resources/python", inhalt);
    snprintf(start, sizeof start, "%s/Resources/app/start.py", inhalt);

    /* Angaben ohne „-psn_…“ (so rief der Finder früher Programme auf); an erster Stelle steht das Startprogramm */
    char **a = calloc((size_t)argc + 1, sizeof *a); Py_ssize_t zahl = 0;
    if (!a) return 71;
    a[zahl++] = start;
    for (int i = 1; i < argc; i++) if (strncmp(argv[i], "-psn_", 5) != 0) a[zahl++] = argv[i];

    /* abgeschottet: keine PYTHON…-Umgebungsvariablen, keine Pakete des Benutzers, nichts wird in die unterschriebene App geschrieben */
    PyPreConfig vor; PyPreConfig_InitIsolatedConfig(&vor); vor.utf8_mode = 1;
    PyStatus st = Py_PreInitialize(&vor);
    if (PyStatus_Exception(st)) Py_ExitStatusException(st);
    PyConfig c; PyConfig_InitIsolatedConfig(&c);
    c.parse_argv = 0; c.write_bytecode = 0; c.install_signal_handlers = 1;
    st = PyConfig_SetBytesString(&c, &c.program_name, ich);
    if (!PyStatus_Exception(st)) st = PyConfig_SetBytesString(&c, &c.executable, ich);
    if (!PyStatus_Exception(st)) st = PyConfig_SetBytesString(&c, &c.home, heim);
    if (!PyStatus_Exception(st)) st = PyConfig_SetBytesString(&c, &c.run_filename, start);
    if (!PyStatus_Exception(st)) st = PyConfig_SetBytesArgv(&c, zahl, a);
    if (!PyStatus_Exception(st)) st = Py_InitializeFromConfig(&c);
    PyConfig_Clear(&c);
    if (PyStatus_Exception(st)) Py_ExitStatusException(st);
    return Py_RunMain();
}
