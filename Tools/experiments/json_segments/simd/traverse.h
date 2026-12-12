    if (saved) {
        size_t regions=(n+4095)/4096;
        size_t roots=LEVEL==3 && regions>1 ? (regions+63)/64 : 0;
        if (*saved) {
            const uint64_t *top=saved+1, *mid=top+roots;
            size_t nr=roots ? 0 : regions;
            for (size_t k=0;k<roots;k++) nr+=_mm_popcnt_u64(top[k]);
            const uint64_t *leaf=mid+nr;
            Py_ssize_t start=0;
            for(size_t k=0;k<(regions+63)/64;k++) {
                uint64_t region=roots ? top[k] : _bzhi_u64(~0ULL,Py_MIN(64,regions-64*k));
                while(region) {
                    size_t r=64*k+__builtin_ctzll(region);
                    uint64_t bits=*mid++;
                    while(bits) {
                        size_t b=64*r+__builtin_ctzll(bits);
                        uint64_t m=*leaf++;
                        Py_ssize_t off=b*64;
                        if (__builtin_popcountll(m)>4) {
                            if(off>start) memcpy(p+pos,src+start,off-start);
                            pos+=off-start;
                            Py_ssize_t len=Py_MIN(64,n-off);
                            pos=emitpair(p,pos,src+off,len,map);
                            start=off+len;
                        } else while(m) {
                            Py_ssize_t at=off+__builtin_ctzll(m);
                            if(at>start) memcpy(p+pos,src+start,at-start);
                            pos+=at-start;
                            uint8_t c=src[at];
                            uint16_t code=map[c];
                            if (code==1) {
                                memcpy(p+pos,"\\u00",4);
                                p[pos+4]="0123456789abcdef"[c>>4];
                                p[pos+5]="0123456789abcdef"[c&15];
                                pos+=6;
                            } else {
                                memcpy(p+pos,&code,2);
                                pos+=2;
                            }
                            start=at+1;
                            m&=m-1;
                        }
                        bits&=bits-1;
                    }
                    region&=region-1;
                }
            }
            if(n>start) memcpy(p+pos,src+start,n-start);
            return pos+(n-start);
        }
        saved+=1+roots+regions;
    }
