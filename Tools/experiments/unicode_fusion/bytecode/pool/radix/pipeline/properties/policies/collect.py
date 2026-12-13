"""Retain every paired timing and summarize each experiment."""
import csv
from pathlib import Path


with open('timings.csv','w') as timings, open('summary.csv','w') as summary:
    t = csv.writer(timings,lineterminator='\n')
    s = csv.writer(summary,lineterminator='\n')
    t.writerow('sweep mode case cpu round first base_ns proof_ns'.split())
    for sweep in ('first','repeat'):
        for mode in ('pure','native','bound'):
            root = Path('.' if sweep=='first' else sweep)/mode
            with open(root/'summary.csv') as f:
                reader = csv.reader(f)
                fields = next(reader)
                if (sweep,mode)==('first','pure'):
                    s.writerow([*('sweep','mode'),*fields])
                for row in reader:
                    s.writerow([sweep,mode,*row])
            for cpu in range(1,6):
                with open(root/f'cpu-{cpu}.csv') as f:
                    reader = csv.reader(f)
                    next(reader)
                    for row in reader:
                        t.writerow([sweep,mode,*row[:6]])
