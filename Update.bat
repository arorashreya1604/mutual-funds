@echo off
cd /d "%~dp0"
echo Fetching the latest NAVs. This can take a few minutes.
C:\Users\arora\mutual-funds-env\Scripts\python get_navs.py && C:\Users\arora\mutual-funds-env\Scripts\python prepare.py
C:\Users\arora\mutual-funds-env\Scripts\python -m streamlit run Home.py
pause
