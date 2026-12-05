@echo off
rem Copy this file to start.local.bat (not committed) and fill in the paths.

rem Python of the training virtual environment (has ROCm torch, transformers, peft)
set PRISM_PYTHON=C:\path\to\venv\Scripts\python.exe

rem Training code repository (folder that contains src\anonymization\student_prompts.py)
set PRISM_REPO=C:\path\to\training-repo

rem Use only one GPU (index as seen by the driver). Check that it takes effect.
set HIP_VISIBLE_DEVICES=1
