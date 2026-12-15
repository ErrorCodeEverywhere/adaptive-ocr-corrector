import collections
def dist(a,b):
    if not b:return len(a)
    eq=collections.Counter()
    for i,w in enumerate(b):eq[w]|=1<<i
    vp,vn,d=-1,0,len(b)
    top=1<<(d-1)
    for w in a:
        x=eq[w]|vn
        z=(((x&vp)+vp)^vp)|x
        hp=vn|~(z|vp);hn=vp&z
        d+=bool(hp&top)-bool(hn&top)
        hp=(hp<<1)|1
        vp=(hn<<1)|~(z|hp)
        vn=hp&z
    return d
