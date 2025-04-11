#!/bin/sh

#
# build-executable.sh
#
# Build the inglock executable from the pyinglock.py source file using Cython.
# This script assumes that Cython and the Python development headers are installed. 
# 

cython3 inglock.py --embed -o inglock.c
gcc -Os  -I /usr/include/python3.11 inglock.c -lpython3.11 -o inglock
rm -f inglock.c

