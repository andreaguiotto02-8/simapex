# -*- coding: utf-8 -*-
import traceback

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 3 and sys.argv[1] == "--lezione":      # q23: processo di registrazione, a priorità bassa
        from simapex.lezione import figlio
        figlio(sys.argv[2:])
        raise SystemExit(0)
    try:
        from simapex.server import main
        main()
    except Exception:
        try:
            from simapex.server import scrivi_log
            scrivi_log(traceback.format_exc())
        except Exception:
            pass
