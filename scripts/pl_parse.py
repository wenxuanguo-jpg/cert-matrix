import csv,re,json,sys
from collections import defaultdict

def load(tsv):
    pages=defaultdict(list)
    with open(tsv,encoding='utf-8') as f:
        rd=csv.reader(f,delimiter='\t',quoting=csv.QUOTE_NONE)
        next(rd)
        for row in rd:
            if len(row)<12 or row[11].startswith('###'): continue
            lvl=row[0]
            if lvl!='5': continue
            pages[int(row[1])].append((float(row[6]),float(row[7]),float(row[8]),float(row[9]),row[11]))
    return pages

def col_of(x, bounds):
    for i in range(len(bounds)-1):
        if bounds[i] <= x < bounds[i+1]: return i
    return len(bounds)-2

def parse(tsv, bounds):
    pages=load(tsv)
    rows=[]
    for p in sorted(pages):
        words=pages[p]
        # row anchors: pure integer in lp column
        anchors=[]
        for (x,y,w,h,t) in words:
            if x < bounds[1]-2 and re.fullmatch(r'\d{1,6}', t) and y < 820:
                anchors.append((y+h/2, int(t)))
        anchors.sort()
        if not anchors: continue
        # boundaries between rows = midpoint
        segs=[]
        for i,(cy,lp) in enumerate(anchors):
            top = (anchors[i-1][0]+cy)/2 if i>0 else cy-30
            bot = (anchors[i+1][0]+cy)/2 if i+1<len(anchors) else cy+30
            segs.append([top,bot,lp,defaultdict(list)])
        for (x,y,w,h,t) in words:
            cy=y+h/2
            if y>815 or y<115: continue
            for s in segs:
                if s[0] <= cy < s[1]:
                    s[3][col_of(x+w/2,bounds)].append((round(y,1),x,t))
                    break
        for top,bot,lp,cols in segs:
            out=[lp]
            for c in range(1,len(bounds)-1):
                ws=sorted(cols.get(c,[]))
                out.append(' '.join(t for _,_,t in ws))
            rows.append([p]+out)
    return rows

if __name__=='__main__':
    tsv=sys.argv[1]; out=sys.argv[2]
    bounds=[float(b) for b in sys.argv[3].split(',')]
    rows=parse(tsv,bounds)
    json.dump(rows,open(out,'w'),ensure_ascii=False)
    print(len(rows))
