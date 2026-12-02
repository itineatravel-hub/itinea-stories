import asyncio, random, math, html
from playwright.async_api import async_playwright
import pathlib; OUT=str(pathlib.Path(__file__).parent)+'/'
ITEMS=[("budget","RÉCAP","BUDGET"),("vols","ÉTAPE 1","VOLS"),("itineraire","ÉTAPE 2","ITINÉRAIRE"),
       ("hebergement","ÉTAPE 3","HÉBERGEMENT"),("transports","ÉTAPE 4","TRANSPORTS"),("activites","ÉTAPE 5","ACTIVITÉS")]
def brush(x,y,w,h,color,seed,op=1):
    r=random.Random(seed); n=34
    top=[(x+w*i/n, y+r.uniform(-h*.035,h*.035)+math.sin(i/4+seed)*h*.04) for i in range(n+1)]
    right=[(x+w+r.uniform(-h*.15,h*.1), y+h*j/6) for j in range(1,6)]
    bot=[(x+w*(n-i)/n, y+h+r.uniform(-h*.035,h*.035)+math.sin(i/3+seed)*h*.04) for i in range(n+1)]
    left=[(x+r.uniform(-h*.12,h*.12), y+h*(6-j)/6) for j in range(1,6)]
    pts=top+right+bot+left
    mids=[((pts[i][0]+pts[(i+1)%len(pts)][0])/2,(pts[i][1]+pts[(i+1)%len(pts)][1])/2) for i in range(len(pts))]
    d=f"M{mids[-1][0]:.1f},{mids[-1][1]:.1f} "+" ".join(f"Q{pts[i][0]:.1f},{pts[i][1]:.1f} {mids[i][0]:.1f},{mids[i][1]:.1f}" for i in range(len(pts)))+"Z"
    s=f'<path d="{d}" fill="{color}" opacity="{op}"/>'
    # stries de pinceau (bandes plus claires)
    for k in range(7):
        yy=y+r.uniform(.08,.92)*h; x0=x+r.uniform(0,w*.5); x1=x0+r.uniform(w*.3,w*.6)
        s+=f'<path d="M{x0:.0f},{yy:.0f} L{min(x1,x+w):.0f},{yy+r.uniform(-2,2):.0f}" stroke="#fff" stroke-opacity="{r.uniform(.08,.2):.2f}" stroke-width="{r.uniform(1,3):.1f}" stroke-linecap="round"/>'
    # bords effilochés
    for k in range(10):
        yy=y+r.uniform(0,h); xx=x+w+r.uniform(-h*.1,h*.25)
        s+=f'<path d="M{x+w-h*.3:.0f},{yy:.0f} L{xx:.0f},{yy+r.uniform(-3,3):.0f}" stroke="{color}" stroke-opacity="{op}" stroke-width="{r.uniform(2,6):.1f}" stroke-linecap="round"/>'
    return s
def rays(cx,cy,color):
    s=''
    for i,a in enumerate([-60,-30,0,30,60]):
        t=math.radians(a); r0,r1=18,34+(i%2)*6
        s+=f'<path d="M{cx+r0*math.cos(t):.0f},{cy+r0*math.sin(t):.0f} L{cx+r1*math.cos(t):.0f},{cy+r1*math.sin(t):.0f}" stroke="{color}" stroke-width="4" stroke-linecap="round"/>'
    return s
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(); pg=await b.new_page(viewport={'width':1600,'height':220},device_scale_factor=2)
        for slug,small,big in ITEMS:
            W2=max(420, 46*len(big)+120); W1=max(200, 22*len(small)+90)
            x2=20; x1=x2+(W2-W1)/2
            svg=f'''<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="220" viewBox="0 0 1600 220">
            {brush(x1,22,W1,62,'#48608a',hash(slug)%999)}
            {brush(x2,88,W2,100,'#f06c66',hash(slug)%777+1,.85)}
            <text x="{x1+W1/2}" y="66" text-anchor="middle" font-family="Ubuntu" font-weight="500" font-size="34" fill="#fff" letter-spacing="1">{html.escape(small)}</text>
            <text x="{x2+W2/2}" y="158" text-anchor="middle" font-family="Ubuntu" font-weight="500" font-size="62" fill="#fff" letter-spacing="1">{html.escape(big)}</text>
            {rays(x2+W2+10,138,'#48608a')}
            </svg>'''
            await pg.set_content(f'<html><body style="margin:0;background:transparent">{svg}</body></html>')
            await pg.screenshot(path=OUT+slug+'.png',omit_background=True,clip={'x':0,'y':0,'width':1600,'height':220})
            print(slug,W2)
        await b.close()
asyncio.run(main())
