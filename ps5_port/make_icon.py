#!/usr/bin/env python3
"""Create a simple original diagnostic title icon, without game assets."""
import struct,zlib
from pathlib import Path

def make_icon(path):
    n=512
    def chunk(t,b): return struct.pack('>I',len(b))+t+b+struct.pack('>I',zlib.crc32(t+b)&0xffffffff)
    rows=[]
    for y in range(n):
        row=bytearray([0])
        for x in range(n):
            # Original stylized spacecraft silhouette with blue/orange accents.
            d=abs(x-256)
            if min(x,y,511-x,511-y)<12: c=(28,129,172)
            elif 96<y<380 and d < (y-90)*0.52 and (d> (y-96)*0.20 or d<22): c=(229,241,249)
            elif 369<=y<=423 and d<13: c=(255,149,54)
            elif 388<y<400 and 65<x<447: c=(28,129,172)
            else: c=(8+y//36,19+y//28,38+y//18)
            row.extend(c)
        rows.append(row)
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',n,n,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(rows),9))+chunk(b'IEND',b''))
if __name__=='__main__': make_icon(Path(__file__).resolve().parents[1]/'out/PPSA99201/sce_sys/icon0.png')
