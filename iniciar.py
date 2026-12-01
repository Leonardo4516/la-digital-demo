#!/usr/bin/env python3
"""Lanzador interactivo para la demo de La Digital.

Permite ejecutar los componentes del proyecto de forma inmediata y sin complicaciones.
"""
import os
import subprocess
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEMO_DIR = os.path.join(BASE_DIR, "demo_telegram")


def print_banner():
    print("=" * 65)
    print("      LA DIGITAL · ASISTENTE COMERCIAL INTELIGENTE (DEMO)")
    print("=" * 65)
    print("1. Iniciar Panel Web (Dashboard en http://127.0.0.1:8000)")
    print("2. Correr las 143 Pruebas Unitarias e Integración")
    print("3. Ejecutar Prueba de Carga Masiva (200 clientes en 0.8 s)")
    print("4. Iniciar Bot de Telegram (requiere TELEGRAM_BOT_TOKEN)")
    print("5. Salir")
    print("=" * 65)


def run_dashboard():
    print("\nIniciando Panel Web en http://127.0.0.1:8000 ...")
    print("Abre tu navegador en: http://127.0.0.1:8000")
    print("Presiona Ctrl + C para detener el servidor.\n")
    subprocess.run([sys.executable, os.path.join(DEMO_DIR, "dashboard.py")])


def run_tests():
    print("\nEjecutando suite de 143 pruebas...\n")
    subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", os.path.join(DEMO_DIR, "tests"), "-v"])


def run_benchmark():
    print("\nEjecutando prueba de estrés: 200 clientes concurrentes, 1.200 mensajes...\n")
    subprocess.run([sys.executable, os.path.join(DEMO_DIR, "prueba_carga.py"), "200", "6"])


def run_bot():
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        print("\n[AVISO] No se ha definido la variable TELEGRAM_BOT_TOKEN.")
        token_input = input("Pega tu token de Telegram aquí (o presiona Enter para cancelar): ").strip()
        if not token_input:
            print("Operación cancelada. El bot requiere un token.")
            return
        os.environ["TELEGRAM_BOT_TOKEN"] = token_input
    print("\nIniciando Bot de Telegram...")
    subprocess.run([sys.executable, os.path.join(DEMO_DIR, "bot.py")])


def main():
    if len(sys.argv) > 1:
        arg = sys.argv[1].lower()
        if arg in ("dashboard", "panel", "web"):
            run_dashboard()
            return
        if arg in ("tests", "test", "pruebas"):
            run_tests()
            return
        if arg in ("carga", "benchmark", "estres"):
            run_benchmark()
            return
        if arg in ("bot", "telegram"):
            run_bot()
            return

    while True:
        print_banner()
        opcion = input("Selecciona una opción [1-5]: ").strip()
        if opcion == "1":
            run_dashboard()
            break
        elif opcion == "2":
            run_tests()
            break
        elif opcion == "3":
            run_benchmark()
            break
        elif opcion == "4":
            run_bot()
            break
        elif opcion in ("5", "q", "exit"):
            print("Hasta luego.")
            break
        else:
            print("\nOpción no válida. Por favor selecciona entre 1 y 5.\n")


if __name__ == "__main__":
    main()
