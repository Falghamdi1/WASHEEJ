import sys
from openpyxl import load_workbook
src,dst=sys.argv[1],sys.argv[2]
DROP={'اللقطة الشهرية':('pricing_index',),'الأحداث والتفاعلات':('label_intent','label_topic','label_competitor_mention'),'التسميات':('secondary_scenario','scenario_variant')}
wb=load_workbook(src); keys=sum(DROP.values(),())
for sh,ks in DROP.items():
    ws=wb[sh]; hdr=[c.value for c in ws[1]]
    idx=[i for i,h in enumerate(hdr,1) if h and any(k in str(h) for k in ks)]
    for i in sorted(idx,reverse=True): ws.delete_cols(i)
dd=wb['قاموس البيانات']
rows=[r for r in range(2,dd.max_row+1) if dd.cell(r,2).value and any(k in str(dd.cell(r,2).value) for k in keys)]
for r in sorted(rows,reverse=True): dd.delete_rows(r)
wb.save(dst); print('saved',dst)
