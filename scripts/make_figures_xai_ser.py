"""Figures for "Explainable AI for Speech Emotion Recognition: A Systematic Review and
Multidimensional Taxonomy" .

Every number is read from the final extraction workbook, so the figures always match the manuscript.
Output: vector PDF files (fonts embedded, no bitmaps) in the output folder.

Usage
    python make_figures_xai_ser.py Final_Included_Excluded_Studies_XAI_SER_Final.xlsx [output_folder] [refnum.json]

The optional refnum.json maps each study ID (M-xxxx) to its reference number in the compiled paper;
it is used only for the bracketed citations in Fig. 11. Without it, Fig. 11 shows study IDs.

Requirements: openpyxl, numpy, pandas, matplotlib, seaborn.
The workbook is read with cached values (data_only=True). If counts come out empty,
open the workbook in Excel, save it once (so formulas are calculated), and run again.

Figures produced (manuscript number in brackets):
    fig_prisma.pdf        [Fig. 2]  PRISMA 2020 flow diagram
    fig_taxonomy.pdf      [Fig. 3]  primary XAI-centred taxonomy
    fig_years.pdf         [Fig. 4]  reports per year and publication type
    fig_rq1.pdf           [Fig. 5]  D1 by year and by method family
    fig_rq2.pdf           [Fig. 6]  explained target and D2 x D3 heatmap
    fig_methods.pdf       [Fig. 7]  explanation methods by family
    fig_rq3_heatmap.pdf   [Fig. 8]  method family x explained target
    fig_rq4_eval.pdf      [Fig. 9]  evaluation evidence and tests by family
    fig_rq4_data.pdf      [Fig. 10] corpus, language, elicitation, explained system
    fig_agenda.pdf        [Fig. 11] research agenda
fig_concept.pdf       [Fig. 1]  conceptual overview
"""
import os, sys, re, json, collections, textwrap
import openpyxl
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrowPatch
from matplotlib.ticker import MaxNLocator
import seaborn as sns
import pandas as pd

WB = sys.argv[1] if len(sys.argv) > 1 else 'Final_Included_Excluded_Studies_XAI_SER_Final.xlsx'
OUT = sys.argv[2] if len(sys.argv) > 2 else 'figures'
os.makedirs(OUT, exist_ok=True)

# =====================================================================================
# 1. DATA (all counts come from the workbook)
# =====================================================================================

wb = openpyxl.load_workbook(WB, data_only=True)

def rows(sheet, start):
    return [r for r in wb[sheet].iter_rows(min_row=start, values_only=True) if r[0]]

EL = {r[0]: r for r in rows('Eligibility', 5)}
EX = {r[0]: r for r in rows('Extraction', 5)}
TX = {r[0]: r for r in rows('Taxonomy', 5)}
QH = {r[0]: r for r in rows('QA', 5)}
SY = [r for r in rows('Synthesis', 5)]
PR = {r[0]: r for r in rows('PRISMA', 5)}

INC = [m for m, r in EL.items() if r[1] == 'Include']
EXC = [m for m, r in EL.items() if r[1] == 'Exclude']
N = len(INC)

# ---------------------------------------------------------------- citation keys
NEWKEY = {m: 'xaiser' + m.replace('-', '') for m in INC}
for m in INC:
    if EL[m][11]:
        NEWKEY[m] = EL[m][11]  # BibTeX key column
KEY = NEWKEY
KEY['M-0444'] = 'xaiserS18,xaiserS09'  # journal extension cited with its conference version
COMPANION = [m for m, r in EL.items() if r[1] == 'Companion']

def cite(ids):
    return '\\cite{' + ','.join(KEY[i] for i in sorted(ids, key=lambda x: INC.index(x) if x in INC else 0)) + '}'

# ---------------------------------------------------------------- synthesis lists
SYN = collections.defaultdict(dict)
for r in SY:
    ids = [x.strip() for x in str(r[4] or '').split(',') if x.strip()]
    SYN[r[0]][r[1]] = ids

METHODS = SYN['XAI method']
TARGETS = SYN['Explanation target']
GROUPS = SYN['Explained system / broad group']
CORPORA = SYN['Named corpus in evaluated pipeline']
YEARS = SYN['Publication year']
VALID = SYN['Validation / sensitivity']

# M-0582 rows in synthesis list Grad-CAM etc.; ensure LRP/contrastive included
FAMILY = {
    'Shapley-value attribution': ['SHAP'],
    'Perturbation / surrogate attribution': ['LIME', 'Permutation importance', 'Occlusion'],
    'Gradient / propagation attribution': ['Grad-CAM', 'Grad-CAM++', 'Integrated Gradients', 'DeepLIFT',
                                           'Layer-wise Relevance Propagation (LRP)'],
    'Model-internal inspection': ['Attention analysis', 'Learned filters', 'Network weights', 'Decision coefficients', 'Tree importance',
                                  'Layer probing', 'TCAV', 'Class model visualisation'],
    'Generative, contrastive or example-based': ['Generated rationale', 'Generated caption', 'Generative audio',
                                                 'Counterfactual audio', 'Contrastive acoustic cues', 'Cue saliency'],
}
for fam, ms in FAMILY.items():
    for mth in ms:
        assert mth in METHODS, mth
assert set(sum(FAMILY.values(), [])) == set(METHODS), set(METHODS) - set(sum(FAMILY.values(), []))
FAM_IDS = {f: sorted(set(sum((METHODS[m] for m in ms), []))) for f, ms in FAMILY.items()}

# methods per report
REP_METHODS = collections.defaultdict(list)
for m, ids in METHODS.items():
    for i in ids:
        REP_METHODS[i].append(m)
n_multi = sum(1 for i in INC if len(REP_METHODS[i]) > 1)
n_multifam = sum(1 for i in INC if sum(1 for f in FAM_IDS if i in FAM_IDS[f]) > 1)

# dominant method = first method listed in Taxonomy D4 (mapped to synthesis names)
def dominant(i):
    first = str(TX[i][4]).split(',')[0].strip()
    first = {'Discounted Grad-CAM': 'Grad-CAM'}.get(first, first)
    for m in METHODS:
        if first.lower().startswith(m.lower()) or m.lower().startswith(first.lower()):
            if i in METHODS[m]:
                return m
    return REP_METHODS[i][0]
DOM = {i: dominant(i) for i in INC}
DOM_COUNT = collections.Counter(DOM.values())

# ---------------------------------------------------------------- D1 relation groups
D1MAP = {
 'Analysis of fitted predictor or its learned subsystem': 'Post-hoc analysis of a trained model',
 'Post-training probing of a learned decision pathway': 'Post-hoc analysis of a trained model',
 'Learned internal mechanism analysed': 'Inspection of a built-in model component',
 'Internal attention analysis plus post-hoc attribution': 'Combined: built-in component and post-hoc method',
 'Jointly trained explanatory modules plus post-hoc attribution': 'Combined: built-in component and post-hoc method',
 'Post-hoc explanation used in feature construction or selection': 'Explanation-guided learning or feature selection',
 'Built-in importance used in feature selection': 'Explanation-guided learning or feature selection',
 'Built-in importance or component plus post-hoc attribution': 'Combined: built-in component and post-hoc method',
 'Explanatory output learned jointly with the task': 'Explanation generated by design',
 'Purpose-built explanation network and saliency intervention': 'Explanation generated by design',
 'Retrieval and cue phrases attached to classifier output': 'Explanation generated by design',
}
D1 = {i: D1MAP[TX[i][1]] for i in INC}
D1_ORDER = ['Post-hoc analysis of a trained model', 'Inspection of a built-in model component', 'Explanation generated by design',
            'Combined: built-in component and post-hoc method', 'Explanation-guided learning or feature selection']
D1_IDS = {k: [i for i in INC if D1[i] == k] for k in D1_ORDER}
D1_SUB = collections.defaultdict(list)
for i in INC:
    D1_SUB[(D1[i], TX[i][1])].append(i)

# ---------------------------------------------------------------- D2 temporal
def d2(v):
    v = str(v)
    if v.startswith('Reported evidence summarized'):
        return 'Aggregated'
    if v.startswith('Temporal correspondence unresolved'):
        return 'Unresolved'
    return 'Localized'
D2 = {i: d2(TX[i][2]) for i in INC}
D2_ORDER = ['Localized', 'Aggregated', 'Unresolved']
D2_IDS = {k: [i for i in INC if D2[i] == k] for k in D2_ORDER}

# ---------------------------------------------------------------- D3 targets
D3_ORDER = ['Acoustic features / descriptors', 'Time–frequency regions / spectral bands', 'Learned representations / model states',
            'Learned frame- or word-level evidence', 'Boosted or transformed coordinates', 'Indexed features (mapping limited)',
            'Named concepts and cues', 'Mixed representations across outputs']
D3 = {}
for k in D3_ORDER:
    for i in TARGETS[k]:
        D3[i] = k
assert len(D3) == N

# ---------------------------------------------------------------- delivery format
def deliv(v):
    v = str(v)
    if 'audio' in v.lower() or 'audible' in v.lower():
        return 'Includes audible output'
    if v.startswith('Text'):
        return 'Verbal (text, cue phrases)'
    if v.startswith('Prose'):
        return 'Ranked list or prose'
    return 'Visual (plot, map, table)'
DELIV = {i: deliv(TX[i][5]) for i in INC}
DELIV_ORDER = ['Visual (plot, map, table)', 'Ranked list or prose', 'Verbal (text, cue phrases)', 'Includes audible output']
DELIV_IDS = {k: [i for i in INC if DELIV[i] == k] for k in DELIV_ORDER}

# ---------------------------------------------------------------- speech information explained (whole-SER attribute)
CHANNEL = {i: TX[i][7] for i in INC}
INPUT = {i: TX[i][8] for i in INC}
LEX = [i for i in INC if CHANNEL[i] == 'Acoustic and lexical']
LEX_ONLY = [i for i in INC if CHANNEL[i] == 'Lexical']
ANY_LEX = LEX + LEX_ONLY
ACO_ONLY = [i for i in INC if CHANNEL[i] == 'Acoustic']
TRANS_IN = [i for i in INC if INPUT[i] == 'Audio and transcript']

# ---------------------------------------------------------------- evaluation
FID = VALID['Direct prediction faithfulness']
ROB = VALID['Controlled robustness of explanation or cue outputs']
STAB = VALID['Repeated-run stability of explanations']
HUMAN = VALID['Human evaluation of explanations']
TASK = VALID['Human task performance with explanation conditions']
AGREE = VALID['Human annotation agreement without utility test']
CLAIM = VALID['Stability claim without adequate procedure']
AUTO = VALID['Automated scoring of generated rationales']
ANY_VALID = sorted(set(FID) | set(ROB) | set(STAB) | set(HUMAN) | set(TASK) | set(AUTO))
DESCRIPTIVE = [i for i in INC if i not in ANY_VALID]
PRED = [i for i in INC if float(QH[i][10] or 0) > 0]  # Q6 > 0
PRED_FULL = [i for i in INC if float(QH[i][10] or 0) == 1]

# ---------------------------------------------------------------- QA
QA_TOTAL = {i: (float(QH[i][12]) if QH[i][12] not in (None, '') else None) for i in EL}
QA_RES = {i: QH[i][4] for i in EL}
QA_FAIL_INC = [i for i in INC if QA_RES[i] != 'Pass']

# ---------------------------------------------------------------- corpora: language & elicitation
CORPUS = {
 'EmoDB': ('German', 'Acted (scripted)'),
 'RAVDESS': ('English', 'Acted (scripted)'),
 'TESS': ('English', 'Acted (scripted)'),
 'SAVEE': ('English', 'Acted (scripted)'),
 'CREMA-D': ('English', 'Acted (scripted)'),
 'IEMOCAP': ('English', 'Acted (scripted and improvised)'),
 'MSP-IMPROV': ('English', 'Acted (scripted and improvised)'),
 'MSP-Podcast': ('English', 'Naturalistic (podcast)'),
 'MELD': ('English', 'Broadcast / film / radio'),
 'EmoFilm': ('English; Italian; Spanish', 'Broadcast / film / radio'),
 'eNTERFACE’05': ('English', 'Induced'),
 'ESD': ('English; Mandarin', 'Acted (scripted)'),
 'EmoV-DB': ('English', 'Acted (scripted)'),
 'JL Corpus': ('English', 'Acted (scripted)'),
 'SUSAS': ('English', 'Stress (real and simulated)'),
 'ABC': ('German', 'Induced'),
 'AESSD': ('Greek', 'Acted (scripted)'),
 'AI-Hub': ('Korean', 'Not specified'),
 'CSU 2021': ('Korean', 'Acted and synthetic voices'),
 'CSU 2022': ('Korean', 'Acted and synthetic voices'),
 'ASVP-ESD': ('Multiple / unspecified', 'Mixed media sources'),
 'Author Afrikaans emotional-speech corpus': ('Afrikaans', 'Not specified'),
 'Author Mandarin disyllabic emotional-speech recordings': ('Mandarin', 'Acted (scripted)'),
 'Author emotional speech corpus (HD, preHD and controls)': ('French', 'Spontaneous (clinical narratives)'),
 'CASIA': ('Mandarin', 'Acted (scripted)'),
 'CaFE': ('French', 'Acted (scripted)'),
 'DEMoS': ('Italian', 'Induced'),
 'DES': ('Danish', 'Acted (scripted)'),
 'Danish emotional speech database': ('Danish', 'Acted (scripted)'),
 'EYASE': ('Arabic', 'Broadcast / film / radio'),
 'Emo-IIT': ('Romanian', 'Acted (scripted)'),
 'EmoTa': ('Tamil', 'Acted (scripted)'),
 'Polish emotional speech database': ('Polish', 'Acted (scripted)'),
 'SUBESCO': ('Bangla', 'Acted (scripted)'),
 'ShEMO': ('Persian', 'Broadcast / film / radio'),
 'Urdu emotional speech corpus': ('Urdu', 'Spontaneous (talk shows)'),
 'CMU-MOSEI': ('English', 'Naturalistic (online video)'),
 'M3ED': ('Mandarin', 'Broadcast / film / radio'),
 'Spanish TV debate corpus': ('Spanish', 'Spontaneous (talk shows)'),
 'SEMOUR+': ('Urdu', 'Acted (scripted)'),
 'BESD': ('Telugu', 'Not specified'),
 'Hindi speech emotion dataset': ('Hindi', 'Not specified'),
}
assert set(CORPUS) == set(CORPORA), set(CORPORA) ^ set(CORPUS)
REP_LANG = collections.defaultdict(set)
REP_ELIC = collections.defaultdict(set)
for c, ids in CORPORA.items():
    langs, elic = CORPUS[c]
    for i in ids:
        for l in langs.split('; '):
            REP_LANG[i].add(l)
        REP_ELIC[i].add(elic)

CORPORA_RAW = {k: list(v) for k, v in CORPORA.items()}
CORPORA = {k: list(v) for k, v in CORPORA.items() if k != 'RAVNESS (as printed)'}
CORPORA['RAVDESS'] = sorted(set(CORPORA['RAVDESS']) | set(CORPORA_RAW.get('RAVNESS (as printed)', [])))
CORPUS = {k: v for k, v in CORPUS.items() if k != 'RAVNESS (as printed)'}
# reports with corpora not listed in synthesis (none expected)
LANG_COUNT = collections.Counter(l for i in INC for l in REP_LANG[i])
ELIC_COUNT = collections.Counter(e for i in INC for e in REP_ELIC[i])
ENG_ONLY = [i for i in INC if REP_LANG[i] and REP_LANG[i] <= {'English'}]
NON_ENG = [i for i in INC if REP_LANG[i] - {'English', 'Not established', 'Multiple / unspecified'}]
ACTED_ONLY = [i for i in INC if REP_ELIC[i] and REP_ELIC[i] <= {'Acted (scripted)'}]

# ---------------------------------------------------------------- sensitivity subsets
GENERAL_AUDIO = ['M-0029', 'M-0208']
UNCLEAR_SUBSET = ['M-0533', 'M-0582', 'M-0812']
def subset_stats(ids):
    n = len(ids)
    mc = collections.Counter(m for i in ids for m in REP_METHODS[i])
    top = mc.most_common(1)[0]
    return dict(
        n=n,
        top=top[0], top_n=top[1],
        shap=sum(1 for i in ids if i in METHODS['SHAP']),
        localized=sum(1 for i in ids if D2[i] == 'Localized'),
        aggregated=sum(1 for i in ids if D2[i] == 'Aggregated'),
        acoustic=sum(1 for i in ids if D3[i] == 'Acoustic features / descriptors'),
        posthoc=sum(1 for i in ids if D1[i] == 'Post-hoc analysis of a trained model'),
        fid=sum(1 for i in ids if i in FID),
        human=sum(1 for i in ids if i in set(HUMAN) | set(TASK)),
        anyv=sum(1 for i in ids if i in ANY_VALID),
    )
fam_rep = list(INC)  # study level: M-0038 is a companion report of M-0444 (FB-01)
SUBSETS = [
 ('All included studies', INC),
 ('Acoustic evidence only', list(ACO_ONLY)),
 ('Excluding unclear RAVDESS subsets', [i for i in INC if i not in UNCLEAR_SUBSET]),
 ('Excluding cross-domain audio studies', [i for i in INC if i not in GENERAL_AUDIO]),
 ('Core set (both exclusions)', [i for i in INC if i not in UNCLEAR_SUBSET + GENERAL_AUDIO]),
]
SENS = [(name, subset_stats(ids)) for name, ids in SUBSETS]

# exclusions
XREASON = {'X1': 'Feature selection or class separation only', 'X2': 'Eligible explanatory output not demonstrated',
           'X3': 'Sung material only', 'X4': 'Speech or transcript evidence not separable from visual or physiological fusion',
           'X5': 'Explained target is training difficulty, not the emotion decision', 'X6': 'Text not derived from spoken speech', 'X7': 'Explained model cannot be identified',
           'Q': 'Below the quality-appraisal threshold'}



# ---------------------------------------------------------------- labels, years, publication type
YEAR = {i: int(EL[i][8]) for i in INC}
YEARS_ORDER = list(range(2021, 2027))

# ---------------------------------------------------------------- publication type (from venue / DOI)
CONF = {'M-0001', 'M-0003', 'M-0005', 'M-0007', 'M-0009', 'M-0016', 'M-0017', 'M-0018', 'M-0031',
        'M-0046', 'M-0049', 'M-0057', 'M-0065', 'M-0073', 'M-0075', 'M-0076', 'M-0086', 'M-0106', 'M-0284', 'M-0443', 'M-0485',
        'M-0492', 'M-0501', 'M-0552', 'M-0569', 'M-0582', 'M-0611', 'M-0782', 'M-0783', 'M-0801',
        'M-0002', 'M-0027', 'M-0176', 'M-0813'}
assert CONF <= set(INC)
NCONF = len(CONF)
NJOUR = N - NCONF

FAM_SHORT = {'Shapley-value attribution': 'Shapley values', 'Perturbation / surrogate attribution': 'Perturbation / surrogate',
             'Gradient / propagation attribution': 'Gradient / propagation', 'Model-internal inspection': 'Model-internal',
             'Generative, contrastive or example-based': 'Generative / contrastive'}

D3_SHORT = {'Acoustic features / descriptors': 'Acoustic descriptors', 'Time–frequency regions / spectral bands': 'Time--frequency regions',
            'Learned representations / model states': 'Learned states', 'Learned frame- or word-level evidence': 'Frame or word evidence',
            'Boosted or transformed coordinates': 'Transformed coordinates', 'Indexed features (mapping limited)': 'Unnamed indices',
            'Named concepts and cues': 'Named concepts and cues', 'Mixed representations across outputs': 'Mixed targets'}
D2_SHORT = {'Localized': 'Localised', 'Aggregated': 'Aggregated', 'Unresolved': 'Unresolved'}


# ---------------------------------------------------------------- PRISMA counts (sheet "PRISMA")
S = {}
# PRISMA numbers
P = {k: v[1] for k, v in PR.items()}
for k in ['Scopus records', 'IEEE Xplore records', 'WoS records', 'ACM DL records', 'Four primary sources', 'ACL Anthology', 'ISCA Archive',
          'Total source occurrences', 'Surplus occurrences after record matching', 'Unique across years', 'Outside screening window',
          'Unique records screened', 'Excluded at title/abstract', 'Reports sought', 'Reports not retrieved', 'Reports assessed for eligibility',
          'Full-text exclusions', 'Included reports', 'Reports of included studies']:
    assert k in P, k
S.update({'PSCO': P['Scopus records'], 'PIEEE': P['IEEE Xplore records'], 'PWOS': P['WoS records'], 'PACM': P['ACM DL records'],
          'PCORE': P['Four primary sources'], 'PACL': P['ACL Anthology'], 'PISCA': P['ISCA Archive'], 'PTOT': P['Total source occurrences'],
          'PDUP': P['Surplus occurrences after record matching'], 'PUNIQ': P['Unique across years'], 'POUT': P['Outside screening window'],
          'PSCR': P['Unique records screened'], 'PTAEX': P['Excluded at title/abstract'], 'PSOUGHT': P['Reports sought'],
          'PNOTRET': P['Reports not retrieved'], 'PASSESS': P['Reports assessed for eligibility'], 'PFTEX': P['Full-text exclusions'],
          'PINC': P['Included reports'], 'PFAM': P['Reports of included studies'],
          'PQASC': P['Eligible reports scored with QA'], 'PQAEX': P['Excluded after quality appraisal']})
_c = 'Citation searching: '
S.update({'CSEEDS': P[_c + 'seeds'], 'CLINKS': P[_c + 'records identified'], 'CBACK': P[_c + 'backward links (references)'],
          'CFWD': P[_c + 'forward links (citing works)'], 'COUT': P[_c + 'outside screening window'], 'CDUP': P[_c + 'duplicate links'],
          'CKNOWN': P[_c + 'already identified'], 'CPRE': P[_c + 'preprints or non-reports'], 'CSCR': P[_c + 'records screened'],
          'CTAEX': P[_c + 'excluded at title/abstract'], 'CSOUGHT': P[_c + 'reports sought'], 'CNOTRET': P[_c + 'reports not retrieved'],
          'CASSESS': P[_c + 'reports assessed for eligibility'], 'CFTEX': P[_c + 'full-text exclusions'],
          'CQASC': P[_c + 'eligible reports scored with QA'], 'CQAEX': P[_c + 'excluded after quality appraisal'],
          'CINC': P['Additional reports from citation searching']})
assert S['PINC'] - S['CINC'] == P['Studies included from database and archive searches']
assert S['PINC'] == N and S['PFAM'] == N + len(COMPANION), 'PRISMA sheet and Eligibility sheet disagree'
# reasons shown in the database branch of Fig. 2 (citation-searching exclusions have their own box)
XN = {k: sum(1 for m in EXC if EL[m][4] == k and EL[m][10] != 'Citation searching') for k in XREASON}
assert sum(v for k, v in XN.items() if k.startswith('X')) == S['PFTEX'], 'Eligibility sheet and PRISMA sheet disagree on database exclusions'
assert sum(1 for m in EXC if EL[m][4].startswith('X') and EL[m][10] == 'Citation searching') == S['CFTEX']

# =====================================================================================
# 2. FIGURES (style follows the authors' original matplotlib scripts)
# =====================================================================================
# ------------------------------------------------------------------ style (from the authors' scripts)
GREEN = '#688A64'; GREEN2 = '#5E7F63'; LGREEN = '#A2B793'; DGREEN = '#355F3B'
BROWN = '#C39A6B'; DBROWN = '#8A542F'; TAUPE = '#A68D73'; LBROWN = '#D9C3A5'
TEXT = '#202433'; GRID = '#D0D0D0'
YEAR_COLS = ['#355f3b', '#91613b', '#6f925d', '#b27b4e', '#a6b58a', '#c69d72']
PIE_COLS = ['#6f925d', '#b27b4e']
D1_COLS = ['#5E8164', '#B88E68', '#95A985', '#D9C3A5', '#355F3B']
FAM_COLS = {'Shapley-value attribution': '#355F3B', 'Perturbation / surrogate attribution': '#6F925D',
            'Gradient / propagation attribution': '#A6B58A', 'Model-internal inspection': '#B27B4E',
            'Generative, contrastive or example-based': '#D2B48C'}
D1_SHORT = ['Post-hoc', 'Built-in component', 'By design', 'Combined', 'Explanation-guided']

sns.set_theme(style='whitegrid')
plt.rcParams.update({
    'font.family': 'DejaVu Sans', 'font.size': 7, 'axes.titlesize': 8, 'axes.titleweight': 'bold',
    'axes.labelsize': 7.5, 'axes.labelweight': 'bold', 'xtick.labelsize': 6.8, 'ytick.labelsize': 6.8,
    'legend.fontsize': 6.5, 'legend.title_fontsize': 7, 'pdf.fonttype': 42, 'ps.fonttype': 42,
    'axes.edgecolor': '#AAAAAA', 'axes.linewidth': 0.6, 'figure.dpi': 150,
})
DW = 7.0    # double-column width (in)
SW = 3.45   # single-column width (in)

def save(fig, name):
    p = os.path.join(OUT, name)
    fig.savefig(p, bbox_inches='tight', pad_inches=0.02, facecolor='white')
    plt.close(fig)
    return p

def bold_ticks(ax, axis='y'):
    for l in (ax.get_yticklabels() if axis == 'y' else ax.get_xticklabels()):
        l.set_fontweight('bold')

def hbar(ax, labels, vals, color, xmax, title, xlabel='Number of studies', pct=False, total=None, bh=0.68):
    xmax = max(xmax, max(vals) * 1.15)  # never clip the longest bar or its label
    y = np.arange(len(labels))
    cols = color if isinstance(color, list) else [color] * len(labels)
    ax.barh(y, vals, color=cols, edgecolor='white', height=bh)
    ax.set_yticks(y); ax.set_yticklabels(labels); ax.invert_yaxis()
    ax.set_xlim(0, xmax)
    for yi, v in zip(y, vals):
        s = f'{v}' + (f' ({100 * v / total:.1f}%)' if pct else '')
        ax.text(v + xmax * 0.012, yi, s, va='center', ha='left', fontsize=6.3, fontweight='bold', color=TEXT)
    ax.set_title(title, pad=6)
    ax.set_xlabel(xlabel)
    ax.grid(axis='x', linestyle='--', linewidth=0.5, alpha=0.5); ax.grid(axis='y', visible=False)
    ax.tick_params(axis='y', length=0)
    sns.despine(ax=ax, top=True, right=True)
    bold_ticks(ax)

def heat(ax, df, title, cbar=True, rot=0, fs=7, cbar_label='Number of studies', vmax=None, xfs=6.5):
    sns.heatmap(df, annot=True, fmt='d', cmap='Greens', linewidths=0.8, linecolor='white', cbar=cbar, ax=ax,
                vmin=0, vmax=vmax, annot_kws={'fontsize': fs, 'fontweight': 'bold'},
                cbar_kws={'label': cbar_label, 'shrink': 0.9, 'pad': 0.03} if cbar else None)
    ax.set_title(title, pad=6)
    ax.set_xlabel(''); ax.set_ylabel('')
    ax.set_xticklabels(ax.get_xticklabels(), rotation=rot, ha='right' if rot else 'center')
    ax.set_yticklabels(ax.get_yticklabels(), rotation=0)
    ax.tick_params(length=0)
    ax.tick_params(axis='x', labelsize=xfs)
    bold_ticks(ax); bold_ticks(ax, 'x')
    if cbar:
        cb = ax.collections[0].colorbar
        cb.locator = MaxNLocator(integer=True); cb.update_ticks()
        cb.solids.set_rasterized(False)
        cb.ax.tick_params(labelsize=6); cb.set_label(cbar_label, fontsize=6.5, fontweight='bold')
        cb.outline.set_visible(False)

def wrap(s, w):
    return textwrap.fill(s, width=w, break_long_words=False, break_on_hyphens=False)

# ================================================================== PRISMA
def prisma_fig(S, XN):
    """PRISMA 2020 flow diagram with database and citation-searching branches; coordinates in inches."""
    C = dict(text='#2F2A24', line='#4B3B34', sep='#DDD6CC', s_id='#D8E5E5', s_scr='#ECE3C1', s_elig='#E7E0D6', s_inc='#D4E5CF',
             nf='#F8F5EF', ne='#6B5642', sf='#EFE9DE', se='#9E8C78', gf='#F4FAF2', ge='#2E8B57', of='#F2F5FA', oe='#4F6D8A')
    W, H = 7.2, 6.05
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis('off')

    def box(x, y, w, h, fc, ec, dashed=False):
        ax.add_patch(Rectangle((x, y), w, h, facecolor=fc, edgecolor=ec, linewidth=0.9,
                               linestyle=(0, (4, 2)) if dashed else 'solid', zorder=3))

    def text(x, y, t, fs=6.3, ha='center', va='center', color=None, wt='bold', style='normal'):
        ax.text(x, y, t, ha=ha, va=va, fontsize=fs, fontweight=wt, style=style, color=color or C['text'], linespacing=1.3, zorder=4)

    def arrow(a, b):
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle='-|>', mutation_scale=7, linewidth=0.8, color=C['line'],
                                     shrinkA=0, shrinkB=0, zorder=2))

    bands = [(4.12, 5.62, 'Identification', C['s_id']), (2.62, 4.06, 'Screening', C['s_scr']),
             (1.05, 2.56, 'Eligibility', C['s_elig']), (0.05, 0.99, 'Included', C['s_inc'])]
    for y0_, y1_, lab, col in bands:
        ax.add_patch(Rectangle((0.02, y0_), 0.28, y1_ - y0_, facecolor=col, edgecolor='none', zorder=0))
        ax.text(0.16, (y0_ + y1_) / 2, lab, rotation=90, ha='center', va='center', fontsize=6.8, fontweight='bold', color=C['text'])
    for yy in (4.09, 2.59, 1.02):
        ax.plot([0.02, W - 0.02], [yy, yy], color=C['sep'], lw=0.6, zorder=0)

    Lx, Lw = 0.40, 2.30      # databases: main column
    Rx, Rw = 2.84, 1.56      # databases: exclusions
    Ox, Ow = 4.58, 1.40      # citation searching: main column
    Ex, Ew = 6.12, 1.04      # citation searching: exclusions
    cx, ox = Lx + Lw / 2, Ox + Ow / 2
    # branch headers
    box(Lx, 5.70, Rx + Rw - Lx, 0.28, '#E9E2D6', C['ne']); text((Lx + Rx + Rw) / 2, 5.84, 'Identification via databases and subject archives', fs=6.4)
    box(Ox, 5.70, Ex + Ew - Ox, 0.28, '#E3EAF2', C['oe']); text((Ox + Ex + Ew) / 2, 5.84, 'Identification via other methods', fs=6.4)

    # ---- identification
    y0, h0 = 4.20, 1.34
    box(Lx, y0, Lw, h0, C['nf'], C['ne'])
    text(cx, y0 + h0 - 0.18, f"Records identified (occurrences, n = {S['PTOT']})", fs=6.0)
    ax.plot([Lx + 0.12, Lx + Lw - 0.12], [y0 + h0 - 0.33, y0 + h0 - 0.33], color='#7A94D8', lw=0.6, zorder=4)
    src = [('Scopus', '#F28C00', S['PSCO']), ('IEEE Xplore', '#00629B', S['PIEEE']), ('WoS', '#5A2CA0', S['PWOS']),
           ('ACM DL', '#111111', S['PACM']), ('ACL Anthology', '#B01E1E', S['PACL']), ('ISCA Archive', '#1F6F8B', S['PISCA'])]
    for k, (name, col, n) in enumerate(src):
        if k < 4:
            sx = Lx + Lw * (1 / 8 + k / 4); sy = y0 + h0 - 0.52
        else:
            sx = Lx + Lw * (1 / 3 + (k - 4) / 3); sy = y0 + h0 - 0.85
        text(sx, sy, name, fs=5.7, color=col)
        text(sx, sy - 0.14, f'(n = {n})', fs=5.4)
    text(cx, y0 + 0.10, f"Top: core databases (n = {S['PCORE']})   Bottom: archives (n = {S['PACL'] + S['PISCA']})", fs=4.9, wt='normal', style='italic', color='#6B5642')
    box(Rx, 4.50, Rw, 0.74, C['sf'], C['se'], dashed=True)
    text(Rx + Rw / 2, 4.50 + 0.37, f"Removed before screening\nDuplicates (n = {S['PDUP']})\nOutside 2021–2026 (n = {S['POUT']})", fs=5.8)

    oy0, oh0 = 4.46, 1.08
    box(Ox, oy0, Ow, oh0, C['of'], C['oe'])
    text(ox, oy0 + oh0 / 2, f"Citation searching, two rounds\n(OpenAlex, {S['CSEEDS']} seeds)\nRecords identified\n(n = {S['CLINKS']})\nBackward n = {S['CBACK']}\nForward n = {S['CFWD']}", fs=5.8)
    ey0, eh0 = 4.24, 1.30
    box(Ex, ey0, Ew, eh0, C['sf'], C['se'], dashed=True)
    text(Ex + Ew / 2, ey0 + eh0 / 2, f"Removed before\nscreening\nBefore 2021\n(n = {S['COUT']})\nDuplicates (n = {S['CDUP']})\nAlready identified\n(n = {S['CKNOWN']})\nPreprints or non-\nreports (n = {S['CPRE']})", fs=5.2)

    # ---- screening
    y1, h1 = 3.46, 0.46
    box(Lx, y1, Lw, h1, C['nf'], C['ne']); text(cx, y1 + h1 / 2, f"Records screened (title and abstract)\n(n = {S['PSCR']})", fs=6.0)
    box(Rx, y1 + 0.03, Rw, 0.40, C['sf'], C['se'], dashed=True); text(Rx + Rw / 2, y1 + h1 / 2, f"Records excluded\n(n = {S['PTAEX']})", fs=5.8)
    box(Ox, y1, Ow, h1, C['of'], C['oe']); text(ox, y1 + h1 / 2, f"Records screened\n(n = {S['CSCR']})", fs=5.8)
    box(Ex, y1 + 0.03, Ew, 0.40, C['sf'], C['se'], dashed=True); text(Ex + Ew / 2, y1 + h1 / 2, f"Records excluded\n(n = {S['CTAEX']})", fs=5.4)
    y2, h2 = 2.72, 0.46
    box(Lx, y2, Lw, h2, C['nf'], C['ne']); text(cx, y2 + h2 / 2, f"Reports sought for retrieval\n(n = {S['PSOUGHT']})", fs=6.0)
    box(Rx, y2 + 0.03, Rw, 0.40, C['sf'], C['se'], dashed=True); text(Rx + Rw / 2, y2 + h2 / 2, f"Reports not retrieved\n(n = {S['PNOTRET']})", fs=5.8)
    box(Ox, y2, Ow, h2, C['of'], C['oe']); text(ox, y2 + h2 / 2, f"Reports sought\n(n = {S['CSOUGHT']})", fs=5.8)
    box(Ex, y2 + 0.03, Ew, 0.40, C['sf'], C['se'], dashed=True); text(Ex + Ew / 2, y2 + h2 / 2, f"Not retrieved\n(n = {S['CNOTRET']})", fs=5.4)

    # ---- eligibility
    y3, h3 = 1.98, 0.46
    box(Lx, y3, Lw, h3, C['gf'], C['ge']); text(cx, y3 + h3 / 2, f"Full-text reports assessed\nfor eligibility (n = {S['PASSESS']})", fs=6.0)
    ey, eh = 1.62, 0.92
    box(Rx, ey, Rw, eh, '#EDF8EA', C['ge'], dashed=True)
    text(Rx + 0.08, ey + eh - 0.07, f"Reports excluded (n = {S['PFTEX']})", fs=5.7, ha='left', va='top')
    rows = [f"X1 class separation only: {XN['X1']}", f"X2 no eligible output: {XN['X2']}", f"X3 sung material only: {XN['X3']}",
            f"X4 speech part not separable: {XN['X4']}", f"X5 training difficulty: {XN['X5']}", f"X6 text not from speech: {XN['X6']}",
            f"X7 model not identified: {XN['X7']}"]
    for k, r in enumerate(rows):
        text(Rx + 0.12, ey + eh - 0.22 - k * 0.094, r, fs=5.0, ha='left', va='top', wt='normal')
    box(Ox, y3, Ow, h3, C['gf'], C['ge']); text(ox, y3 + h3 / 2, f"Reports assessed\n(n = {S['CASSESS']})", fs=5.8)
    box(Ex, y3 + 0.03, Ew, 0.40, '#EDF8EA', C['ge'], dashed=True); text(Ex + Ew / 2, y3 + h3 / 2, f"Excluded at\neligibility (n = {S['CFTEX']})", fs=5.4)
    yq, hq = 1.14, 0.46
    box(Lx, yq, Lw, hq, C['gf'], C['ge']); text(cx, yq + hq / 2, f"Eligible reports appraised\nfor quality (n = {S['PQASC']})", fs=6.0)
    box(Rx, yq + 0.03, Rw, 0.40, '#EDF8EA', C['ge'], dashed=True); text(Rx + Rw / 2, yq + hq / 2, f"Below the QA threshold\n(n = {S['PQAEX']})", fs=5.8)
    box(Ox, yq, Ow, hq, C['gf'], C['ge']); text(ox, yq + hq / 2, f"Appraised for\nquality (n = {S['CQASC']})", fs=5.8)
    box(Ex, yq + 0.03, Ew, 0.40, '#EDF8EA', C['ge'], dashed=True); text(Ex + Ew / 2, yq + hq / 2, f"Below the QA\nthreshold (n = {S['CQAEX']})", fs=5.4)

    # ---- included
    y4, h4 = 0.14, 0.74
    x4, w4 = Lx, Ox + Ow - Lx
    box(x4, y4, w4, h4, C['gf'], C['ge'])
    text(x4 + w4 / 2, y4 + h4 / 2, f"Studies included in the synthesis (n = {S['PINC']}): {S['PINC'] - S['CINC']} via databases and archives, {S['CINC']} via citation searching\n"
                                   f"Reports of included studies (n = {S['PFAM']}): one study is reported in a conference paper and its journal extension\n"
                                   f"(the conference version is counted as a companion report of the same study)", fs=6.1)

    for (a, b) in [((cx, y0), (cx, y1 + h1)), ((cx, y1), (cx, y2 + h2)), ((cx, y2), (cx, y3 + h3)), ((cx, y3), (cx, yq + hq)), ((cx, yq), (cx, y4 + h4)),
                   ((ox, oy0), (ox, y1 + h1)), ((ox, y1), (ox, y2 + h2)), ((ox, y2), (ox, y3 + h3)), ((ox, y3), (ox, yq + hq)), ((ox, yq), (ox, y4 + h4))]:
        arrow(a, b)
    arrow((Lx + Lw, 4.50 + 0.37), (Rx, 4.50 + 0.37)); arrow((Ox + Ow, oy0 + oh0 / 2), (Ex, oy0 + oh0 / 2))
    for yy, hh in ((y1, h1), (y2, h2), (y3, h3), (yq, hq)):
        arrow((Lx + Lw, yy + hh / 2), (Rx, yy + hh / 2)); arrow((Ox + Ow, yy + hh / 2), (Ex, yy + hh / 2))
    p = os.path.join(OUT, 'fig_prisma.pdf')
    fig.savefig(p, facecolor='white'); plt.close(fig)
    return p

# ================================================================== taxonomy (authors' layout)
def taxonomy():
    BLUE_F, YEL_F, GREY_F, GREEN_F = '#DDEAEC', '#F2EBCB', '#E9E4DE', '#DDE8D8'
    BLUE_E, YEL_E, GREY_E, GREEN_E2 = '#B8CACE', '#E3D6A8', '#D0CBC5', '#C7D8C1'
    BRN, DASH_BRN, GRN_E = '#7A5A3A', '#A98966', '#2E8B4E'
    fig, ax = plt.subplots(figsize=(DW, 4.4))
    ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis('off')
    def rect(x, y, w, h, e, f, lw=0.9, ls='-'):
        ax.add_patch(Rectangle((x, y), w, h, linewidth=lw, edgecolor=e, facecolor=f, linestyle=ls))
    def txt(x, y, s, fs=7, wt='normal', ha='center', va='center', rot=0, ls=1.18, color='#1E1E1E'):
        ax.text(x, y, s, fontsize=fs, fontweight=wt, ha=ha, va=va, rotation=rot, linespacing=ls, color=color)
    def arr(x1, y1, x2, y2):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle='-|>', mutation_scale=7, linewidth=0.8, color='black', shrinkA=0, shrinkB=0))
    lx, lw_ = 0.3, 4.2
    cw, gap = 14.85, 0.8
    xs = [5.0 + i * (cw + gap) for i in range(6)]
    xs[4] += 0.6; xs[5] += 0.6
    heads = ['Dimension 1\n(Explanation–Model\nRelationship)', 'Dimension 2\n(Temporal\nResolution)', 'Dimension 3\n(Explained\nTarget)',
             'Dimension 4\n(Explanation\nMethod)', 'Attributes\n(Delivery Format,\nSpeech Information)', 'Attribute\n(Explanation\nEvaluation)']
    hf = [BLUE_F, YEL_F, GREY_F, GREEN_F, '#EFE9DE', '#E6EFE1']
    he = [BLUE_E, YEL_E, GREY_E, GREEN_E2, '#CDBFA9', '#C7D8C1']
    hy, hh = 85.5, 10.5
    for k, (x, f, e, t) in enumerate(zip(xs, hf, he, heads)):
        rect(x, hy, cw, hh, e, f, lw=0.7); txt(x + cw / 2, hy + hh / 2, t, fs=4.7 if k == 4 else 5.2, wt='bold', ls=1.1)
    cqy, cqh = 64.0, 18.5
    rect(lx, cqy, lw_, cqh, GREEN_E2, GREEN_F, lw=0.7); txt(lx + lw_ / 2, cqy + cqh / 2, 'Coding\nQuestion', fs=6.0, wt='bold', rot=90, ls=1.0)
    qs = ['Where does the\nexplanation come\nfrom, relative to\nthe trained model?', 'Is the reported\nevidence located\nwithin the\nutterance?',
          'What does the\nexplanation directly\nrefer to?', 'Which method\nproduced the\nexplanation?', 'How is it delivered,\nand does it cover\nacoustic or also\nlexical evidence?',
          'Is the explanation\nitself tested?']
    qe = [DASH_BRN, DASH_BRN, GRN_E, GRN_E, DASH_BRN, GRN_E]
    for i, x in enumerate(xs):
        rect(x, cqy + 0.3, cw, cqh - 0.6, qe[i], 'white', lw=0.8, ls=(0, (5, 3)))
        txt(x + cw / 2, cqy + cqh - 2.3, 'Coding Question:', fs=5.6, wt='bold', va='top')
        txt(x + cw / 2, cqy + cqh / 2 - 1.8, qs[i], fs=5.4, ls=1.25)
    sep = 60.5
    ax.plot([0.3, 99.7], [sep, sep], color='#D6D2CC', lw=0.7, ls='--')
    for x in xs:
        arr(x + cw / 2, cqy + 0.3, x + cw / 2, sep - 2.0)
    cy, ch = 1.5, 56.0
    rect(lx, cy, lw_, ch, YEL_E, YEL_F, lw=0.7); txt(lx + lw_ / 2, cy + ch / 2, 'Dimension\nCategories', fs=6.0, wt='bold', rot=90, ls=1.2)
    titles = ['Explanation–\nModel\nRelationship', 'Temporal\nResolution', 'Explained\nTarget', 'Explanation\nMethod (family)', 'Delivery Format;\nSpeech\nInformation', 'Explanation\nEvaluation']
    ce = [BRN, BRN, GRN_E, GRN_E, BRN, GRN_E]
    H = set(HUMAN) | set(TASK); R = set(ROB) | set(STAB)
    items = [
        [f'Post-hoc analysis ({len(D1_IDS[D1_ORDER[0]])})', f'Built-in component ({len(D1_IDS[D1_ORDER[1]])})', f'By design ({len(D1_IDS[D1_ORDER[2]])})',
         f'Combined ({len(D1_IDS[D1_ORDER[3]])})', f'Explanation-guided ({len(D1_IDS[D1_ORDER[4]])})'],
        [f'Localised in the\nutterance ({len(D2_IDS["Localized"])})', f'Aggregated ({len(D2_IDS["Aggregated"])})', f'Unresolved ({len(D2_IDS["Unresolved"])})'],
        [f'{D3_SHORT[k].replace("Time--frequency", "Time–frequency")} ({len(TARGETS[k])})' for k in D3_ORDER],
        [f'Shapley values ({len(FAM_IDS["Shapley-value attribution"])})', f'Perturbation or\nsurrogate ({len(FAM_IDS["Perturbation / surrogate attribution"])})',
         f'Gradient or\npropagation ({len(FAM_IDS["Gradient / propagation attribution"])})', f'Model-internal ({len(FAM_IDS["Model-internal inspection"])})',
         f'Generative or\ncontrastive ({len(FAM_IDS["Generative, contrastive or example-based"])})'],
        [f'Visual ({len(DELIV_IDS["Visual (plot, map, table)"])})', f'Ranked list or\nprose ({len(DELIV_IDS["Ranked list or prose"])})',
         f'Verbal text ({len(DELIV_IDS["Verbal (text, cue phrases)"])})', f'Audible ({len(DELIV_IDS["Includes audible output"])})',
         f'Acoustic only ({len(ACO_ONLY)})', f'Acoustic and lexical ({len(LEX)})', f'Lexical only ({len(LEX_ONLY)})'],
        [f'Decision fidelity ({len(FID)})', f'Robustness or\nstability ({len(R)})', f'Human evaluation ({len(H)})',
         f'Automated rationale scoring ({len(AUTO)})', f'Descriptive only ({len(DESCRIPTIVE)})'],
    ]
    for i, x in enumerate(xs):
        rect(x, cy, cw, ch, ce[i], 'white', lw=0.9)
        txt(x + cw / 2, cy + ch - 1.8, titles[i], fs=5.9, wt='bold', va='top', ls=1.0)
        yy = cy + ch - 11.5
        wrapped = [textwrap.wrap(it.replace('\n', ' '), 17, break_long_words=False) for it in items[i]]
        avail = yy - (cy + 1.2) - (0.6 if i == 4 else 0)
        need_lines = 2.1 * sum(len(w) for w in wrapped)
        step = min(1.6, (avail - need_lines) / max(1, len(wrapped) - 1)) if len(wrapped) > 1 else 1.6
        for j, lines in enumerate(wrapped):
            if i == 4 and j == 4:
                ax.plot([x + 0.8, x + cw - 0.8], [yy + 0.9, yy + 0.9], color='#CDBFA9', lw=0.6, ls=':')
                yy -= 0.6
            txt(x + 0.8, yy, '•', fs=5.2, ha='left', va='top')
            txt(x + 2.0, yy, '\n'.join(lines), fs=5.2, ha='left', va='top', ls=1.12)
            yy -= step + 2.1 * len(lines)
    ax.plot([xs[4] - 0.75, xs[4] - 0.75], [cy, hy + hh], color='#A98966', lw=0.7, ls=':')
    txt(xs[4] + cw + gap / 2, cy - 0.2, '', fs=5)
    return save(fig, 'fig_taxonomy.pdf')

# ================================================================== years + publication type
def years():
    cnt = [sum(1 for i in INC if YEAR[i] == y) for y in YEARS_ORDER]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(DW, 2.45), gridspec_kw={'width_ratios': [1.3, 1.0], 'wspace': 0.3})
    bars = a1.bar([str(y) for y in YEARS_ORDER], cnt, color=GREEN2, edgecolor='white', width=0.62)
    a1.set_title('(a) Included studies per year', pad=6)
    a1.set_xlabel('Publication year'); a1.set_ylabel('Number of studies')
    a1.set_ylim(0, max(cnt) + 3); a1.yaxis.set_major_locator(MaxNLocator(integer=True))
    a1.grid(axis='y', linestyle='--', linewidth=0.5, alpha=0.5); a1.grid(axis='x', visible=False)
    for b in bars:
        a1.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.3, int(b.get_height()), ha='center', va='bottom',
                fontsize=6.8, fontweight='bold', color=TEXT)
    a1.tick_params(axis='x', length=0)
    bold_ticks(a1, 'x'); sns.despine(ax=a1)
    w, t, at = a2.pie([NJOUR, NCONF], labels=[f'Journal\n(n = {NJOUR})', f'Conference\n(n = {NCONF})'], autopct='%1.1f%%',
                      startangle=90, counterclock=False, colors=[GREEN2, TAUPE],
                      textprops=dict(color=TEXT, fontweight='bold', fontsize=6.8), wedgeprops=dict(edgecolor='white', linewidth=1.2),
                      labeldistance=1.15, pctdistance=0.6)
    for x in at:
        x.set_color('white'); x.set_fontsize(7)
    a2.set_title('(b) Publication type', pad=6)
    a2.set_aspect('equal')
    return save(fig, 'fig_years.pdf')

# ================================================================== RQ1
def rq1():
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(DW, 2.9), gridspec_kw={'width_ratios': [1.0, 1.15], 'wspace': 0.55})
    bottom = np.zeros(len(YEARS_ORDER))
    for k, d in enumerate(D1_ORDER):
        v = np.array([sum(1 for i in INC if YEAR[i] == y and D1[i] == d) for y in YEARS_ORDER])
        bs = a1.bar([str(y) for y in YEARS_ORDER], v, bottom=bottom, color=D1_COLS[k], edgecolor='white', linewidth=0.8, width=0.62, label=D1_SHORT[k])
        for b, val, bot in zip(bs, v, bottom):
            if val > 0:
                a1.text(b.get_x() + b.get_width() / 2, bot + val / 2, str(val), ha='center', va='center', fontsize=6,
                        fontweight='bold', color='white' if k in (0, 4) else 'black')
        bottom += v
    for i, tot in enumerate(bottom):
        a1.text(i, tot + 0.3, f'n={int(tot)}', ha='center', va='bottom', fontsize=6.5, fontweight='bold')
    a1.set_ylim(0, max(bottom) + 3); a1.yaxis.set_major_locator(MaxNLocator(integer=True))
    a1.set_title('(a) Explanation–model relationship by year', pad=6)
    a1.set_xlabel('Publication year'); a1.set_ylabel('Number of studies')
    a1.grid(axis='y', linestyle='--', alpha=0.7, linewidth=0.6); a1.grid(axis='x', visible=False)
    sns.despine(ax=a1); bold_ticks(a1, 'x')
    fams = list(FAM_IDS)
    labels = [FAM_SHORT[f] for f in fams]
    left = np.zeros(len(fams))
    for k, d in enumerate(D1_ORDER):
        v = np.array([sum(1 for i in FAM_IDS[f] if D1[i] == d) for f in fams])
        a2.barh(np.arange(len(fams)), v, left=left, color=D1_COLS[k], edgecolor='white', height=0.68, label=D1_SHORT[k])
        for j, val in enumerate(v):
            if val > 0:
                a2.text(left[j] + val / 2, j, str(val), ha='center', va='center', fontsize=6, fontweight='bold',
                        color='white' if k in (0, 4) else 'black')
        left += v
    for j, f in enumerate(fams):
        n = len(FAM_IDS[f])
        a2.text(left[j] + 0.3, j, f'{n} ({100 * n / N:.1f}%)', va='center', ha='left', fontsize=6.3)
    a2.set_yticks(np.arange(len(fams))); a2.set_yticklabels([wrap(x, 14) for x in labels])
    a2.set_xlim(0, 27); a2.invert_yaxis()
    a2.set_title('(b) Method family by explanation–model relationship', pad=6)
    a2.set_xlabel('Number of studies')
    a2.grid(axis='x', linestyle='--', linewidth=0.5, alpha=0.5); a2.grid(axis='y', visible=False)
    sns.despine(ax=a2); bold_ticks(a2); a2.tick_params(axis='y', length=0)
    h, l = a1.get_legend_handles_labels()
    fig.legend(h, l, title='Explanation–model relationship', loc='upper center', bbox_to_anchor=(0.5, -0.02), ncol=5, frameon=True,
               edgecolor='#BBBBBB')
    return save(fig, 'fig_rq1.pdf')

# ================================================================== RQ2
def rq2():
    order = sorted(D3_ORDER, key=lambda k: -len(TARGETS[k]))
    lab = [D3_SHORT[k].replace('--', '–') for k in order]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(DW, 2.6), gridspec_kw={'width_ratios': [0.9, 1.25], 'wspace': 0.8})
    hbar(a1, lab, [len(TARGETS[k]) for k in order], GREEN2, 25, '(a) Explained target distribution')
    df = pd.DataFrame([[sum(1 for i in TARGETS[k] if D2[i] == t) for t in D2_ORDER] for k in order], index=lab,
                      columns=['Localised', 'Aggregated', 'Unresolved'])
    heat(a2, df, '(b) Temporal resolution by explained target', xfs=6.2)
    return save(fig, 'fig_rq2.pdf')

# ================================================================== RQ3 heatmap (method family x target)
def rq3():
    fams = list(FAM_IDS)
    df = pd.DataFrame([[sum(1 for i in FAM_IDS[f] if D3[i] == k) for k in D3_ORDER] for f in fams],
                      index=[wrap(FAM_SHORT[f], 14) for f in fams],
                      columns=[wrap(D3_SHORT[k].replace('--', '–').replace('Time–frequency', 'Time– frequency'), 9) for k in D3_ORDER])
    fig, ax = plt.subplots(figsize=(DW, 2.75))
    heat(ax, df, 'Explanation method family by explained target', fs=7.5, xfs=6.0)
    ax.set_xlabel('Explained target (D3)', labelpad=6); ax.set_ylabel('Method family (D4)', labelpad=6)
    return save(fig, 'fig_rq3_heatmap.pdf')

# ================================================================== RQ4 evaluation
def rq4_eval():
    H = set(HUMAN) | set(TASK); R = set(ROB) | set(STAB)
    items = [('Recognition performance', len(PRED), GREEN2), ('Decision fidelity', len(FID), BROWN), ('Robustness of explanation', len(ROB), BROWN),
             ('Repeated-run stability', len(STAB), BROWN), ('Human evaluation', len(HUMAN), BROWN), ('Human task performance', len(TASK), BROWN),
             ('Automated rationale scoring', len(AUTO), BROWN),
             ('Any explanation test', len(ANY_VALID), DBROWN), ('Descriptive only', len(DESCRIPTIVE), LGREEN)]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(DW, 2.75), gridspec_kw={'width_ratios': [0.78, 1.45], 'wspace': 0.95})
    hbar(a1, [a for a, n, c in items], [n for a, n, c in items], [c for a, n, c in items], 78, '(a) Evaluation evidence', pct=True, total=N)
    fams = list(FAM_IDS)
    rows = [('Decision fidelity', set(FID)), ('Robustness / stability', R), ('Human evaluation', H), ('Automated scoring', set(AUTO)), ('Descriptive only', set(DESCRIPTIVE))]
    df = pd.DataFrame([[sum(1 for i in FAM_IDS[f] if i in S_) for f in fams] for _, S_ in rows], index=[r[0] for r in rows],
                      columns=[{'Shapley-value attribution': 'Shapley', 'Perturbation / surrogate attribution': 'Perturb./\nsurrogate', 'Gradient / propagation attribution': 'Gradient/\npropag.', 'Model-internal inspection': 'Model-\ninternal', 'Generative, contrastive or example-based': 'Generative/\ncontrast.'}[f] + f'\n(n={len(FAM_IDS[f])})' for f in fams])
    heat(a2, df, '(b) Explanation tests by method family', fs=7, xfs=5.3)
    return save(fig, 'fig_rq4_eval.pdf')

# ================================================================== RQ4 data contexts
def rq4_data():
    corp = sorted(((len(v), k) for k, v in CORPORA.items()), reverse=True)
    top = [(k, n) for n, k in corp if n >= 4]
    rest = [k for n, k in corp if n < 4]
    top.append((f'{len(rest)} other corpora', len(set(i for k in rest for i in CORPORA[k]))))
    lc = LANG_COUNT
    main_l = [(l, n) for l, n in lc.most_common() if n >= 2]
    small = [l for l, n in lc.items() if n < 2 and l not in ('Not established', 'Multiple / unspecified')]
    langs = main_l + [(f'{len(small)} other languages', len(set(i for i in INC if REP_LANG[i] & set(small)))),
                      ('Not established', len(set(i for i in INC if REP_LANG[i] & {'Not established', 'Multiple / unspecified'})))]
    idw = lambda cats: len(set(i for i in INC if REP_ELIC[i] & set(cats)))
    elic = [('Acted, scripted', idw(['Acted (scripted)'])), ('Acted, scripted + improvised', idw(['Acted (scripted and improvised)'])),
            ('Broadcast, film or radio', idw(['Broadcast / film / radio'])), ('Naturalistic podcast or online video', idw(['Naturalistic (podcast)', 'Naturalistic (online video)'])),
            ('Induced', idw(['Induced'])), ('Spontaneous', idw(['Spontaneous (talk shows)', 'Spontaneous (clinical narratives)'])),
            ('Stress, synthetic or mixed', idw(['Stress (real and simulated)', 'Acted and synthetic voices', 'Mixed media sources'])),
            ('Not specified', idw(['Not specified']))]
    grp = sorted(((len(v), k) for k, v in GROUPS.items()), reverse=True)
    gname = {'Tree / classical ML': 'Tree / classical ML', 'CNN / recurrent / neural ensemble': 'CNN, RNN or ensemble',
             'Specialised or mixed architecture': 'Specialised or mixed', 'Pretrained encoder / Transformer': 'Pretrained encoder /\nTransformer',
             'Language or audio-language model': 'Language or audio-\nlanguage model'}
    fig, axs = plt.subplots(2, 2, figsize=(DW, 4.9))
    fig.subplots_adjust(left=0.2, right=0.97, top=0.94, bottom=0.08, wspace=0.95, hspace=0.62)
    hbar(axs[0, 0], [a for a, n in top], [n for a, n in top], GREEN2, 30, '(a) Corpus context')
    hbar(axs[0, 1], [a for a, n in langs], [n for a, n in langs], TAUPE, 62, '(b) Language context', pct=True, total=N)
    hbar(axs[1, 0], [a for a, n in elic], [n for a, n in elic], GREEN2, 62, '(c) Elicitation context', pct=True, total=N)
    hbar(axs[1, 1], [gname.get(k, k) for n, k in grp], [n for n, k in grp], TAUPE, 22, '(d) Explained system', bh=0.55)
    return save(fig, 'fig_rq4_data.pdf')

# ================================================================== research agenda (authors' layout)
def agenda():
    H = set(HUMAN) | set(TASK)
    refnum = {}
    rf = sys.argv[3] if len(sys.argv) > 3 else os.environ.get('XAI_REFNUM', 'refnum.json')
    if rf and os.path.exists(rf):
        refnum = json.load(open(rf))
    def ids(lst, k=4):
        if refnum:
            nums = sorted(int(refnum[i]) for i in lst if i in refnum)
            head = ', '.join(f'[{x}]' for x in nums[:k])
            return wrap(head, 18) + (f'\n(+{len(nums) - k} more)' if len(nums) > k else '')
        lst = sorted(lst)
        return wrap(', '.join(lst[:k]), 16) + (f'\n(+{len(lst) - k} more)' if len(lst) > k else '')
    loc = D2_IDS['Localized']
    natural = [i for i in INC if REP_ELIC[i] - {'Acted (scripted)', 'Acted (scripted and improvised)', 'Not specified', 'Acted and synthetic voices'}]
    vis = len(DELIV_IDS['Visual (plot, map, table)']) + len(DELIV_IDS['Ranked list or prose'])
    rows = [
        ('No decision-fidelity test', N - len(FID), FID, 'Make explanation faithfulness explicit', 'Deletion, insertion or masking against a matched control'),
        ('No test of the explanation', len(DESCRIPTIVE), ANY_VALID, 'Treat explanation quality as a central evaluation target', 'At least one fidelity, stability or user test, reported apart from accuracy'),
        ('No human evaluation', N - len(H), sorted(H), 'Evaluate explanations with relevant listeners or experts', 'Task performance with and without explanations'),
        ('Not localised in time', N - len(loc), loc, 'Map explanations to time and perceptual units', 'Segment- or word-level evidence aligned with pitch, energy and timing'),
        ('Acted, scripted corpora only', len(ACTED_ONLY), natural, 'Explain naturalistic and conversational speech', 'Cross-corpus stability of explanations'),
        ('English corpora only', len(ENG_ONLY), NON_ENG, 'Broaden languages; report language from the corpus', 'Within- and cross-language comparisons'),
        ('Visual or list delivery only', vis, DELIV_IDS['Verbal (text, cue phrases)'] + DELIV_IDS['Includes audible output'], 'Develop audible, verbal and personalised explanations', 'User study of format and personalisation'),
        ('Unnamed feature indices', len(TARGETS['Indexed features (mapping limited)']), TARGETS['Acoustic features / descriptors'], 'Name the acoustic quantity or word behind every feature', 'Feature-to-cue or feature-to-word mapping in the report'),
        ('Acoustic evidence only', len(ACO_ONLY), LEX, 'Explain what is said and how it is said for the same decision', 'Word- and cue-level evidence with a test for each channel'),
    ]
    n = len(rows); y = np.arange(n)
    fig = plt.figure(figsize=(DW, 4.75))
    gs = fig.add_gridspec(nrows=3, ncols=4, height_ratios=[0.45, 0.75, 8.0], width_ratios=[1.45, 0.8, 1.2, 1.3],
                          left=0.19, right=0.995, bottom=0.09, top=0.985, wspace=0.05, hspace=0.0)
    g = fig.add_subplot(gs[0, 1:4]); g.axis('off')
    g.text(0.5, 0.45, 'Implications for future XAI-SER research', ha='center', va='center', fontsize=8.5, fontweight='bold', color=DBROWN)
    heads = [('Observed gap', GREEN), ('Studies that\naddress the gap', DBROWN), ('Future research\ndirection', DBROWN), ('Minimum evidence\nexpected', DBROWN)]
    for k, (t, c) in enumerate(heads):
        a = fig.add_subplot(gs[1, k]); a.axis('off'); a.text(0.5, 0.5, t, ha='center', va='center', fontsize=6.6, fontweight='bold', color=c)
    ab = fig.add_subplot(gs[2, 0])
    vals = [r[1] for r in rows]
    bars = ab.barh(y, vals, color=GREEN, height=0.62)
    ab.set_yticks(y); ab.set_yticklabels([wrap(r[0], 20) for r in rows], fontsize=6.6, fontweight='bold', color=TEXT)
    ab.invert_yaxis(); ab.set_xlim(0, 70); ab.set_xticks(range(0, 70, 10)); ab.tick_params(axis='y', length=0)
    ab.grid(False)
    for x in range(0, 70, 10):
        ab.axvline(x, color=LGREEN, linestyle='--', linewidth=0.5, alpha=0.6, zorder=0)
    for i in range(n - 1):
        ab.axhline(i + 0.5, color=DBROWN, linestyle=':', linewidth=0.5, alpha=0.35, zorder=0)
    for sp in ['top', 'right', 'left']:
        ab.spines[sp].set_visible(False)
    for r_, v in zip(bars, vals):
        ab.text(v + 0.8, r_.get_y() + r_.get_height() / 2, str(v), ha='left', va='center', fontsize=6.8, fontweight='bold', color=GREEN)
    ab.set_xlabel(f'Number of studies (of {N})', fontsize=6.8)
    ab.tick_params(axis='x', labelsize=6)
    cols = []
    for k in range(1, 4):
        a = fig.add_subplot(gs[2, k]); a.set_xlim(0, 1); a.set_ylim(-0.5, n - 0.5); a.invert_yaxis(); a.axis('off')
        a.plot([0.02, 0.02], [-0.48, n - 0.52], color=DBROWN, linestyle='--', linewidth=0.6, alpha=0.6, clip_on=False)
        for i in range(n - 1):
            a.axhline(i + 0.5, color=DBROWN, linestyle=':', linewidth=0.5, alpha=0.35)
        cols.append(a)
    for i, r in enumerate(rows):
        cols[0].text(0.52, i, ids(r[2], 3), ha='center', va='center', fontsize=5.2, fontweight='bold', color=GREEN, linespacing=1.1)
        cols[1].text(0.52, i, wrap(r[3], 27), ha='center', va='center', fontsize=5.5, fontweight='bold', color=TEXT, linespacing=1.08)
        cols[2].text(0.52, i, wrap(r[4], 30), ha='center', va='center', fontsize=5.5, fontweight='bold', color=TEXT, linespacing=1.08)
    return save(fig, 'fig_agenda.pdf')

def methods():
    """Explanation methods (multi-label), grouped and coloured by method family."""
    fams = list(FAMILY)
    rows = []
    for f in fams:
        for m in sorted(FAMILY[f], key=lambda m: (-len(METHODS[m]), m)):
            rows.append((f, m.replace('Layer-wise Relevance Propagation (LRP)', 'LRP'), len(METHODS[m])))
    fig, ax = plt.subplots(figsize=(SW, 4.6))
    y = np.arange(len(rows))
    ax.barh(y, [r[2] for r in rows], color=[FAM_COLS[r[0]] for r in rows], edgecolor='white', height=0.7)
    ax.set_yticks(y); ax.set_yticklabels([r[1] for r in rows], fontsize=6.3); ax.invert_yaxis()
    for yi, r in zip(y, rows):
        ax.text(r[2] + 0.3, yi, str(r[2]), va='center', ha='left', fontsize=6.0, fontweight='bold', color=TEXT)
    # light separators between families
    k = 0
    for f in fams[:-1]:
        k += len(FAMILY[f])
        ax.axhline(k - 0.5, color='#BBBBBB', lw=0.5, ls=':')
    ax.set_xlim(0, 27); ax.set_xlabel('Number of studies')
    ax.set_title('Explanation methods by method family', pad=6)
    ax.grid(axis='x', linestyle='--', linewidth=0.5, alpha=0.5); ax.grid(axis='y', visible=False)
    ax.tick_params(axis='y', length=0)
    sns.despine(ax=ax); bold_ticks(ax)
    from matplotlib.patches import Patch
    hs = [Patch(facecolor=FAM_COLS[f], label=f'{FAM_SHORT[f]} ({len(FAM_IDS[f])})') for f in fams]
    ax.legend(handles=hs, title='Method family (studies)', loc='lower right', frameon=True, edgecolor='#BBBBBB', fontsize=5.8, title_fontsize=6.2)
    return save(fig, 'fig_methods.pdf')


# ================================================================== Fig. 1 concept (vector)
def concept():
    from matplotlib.patches import FancyBboxPatch
    fig, ax = plt.subplots(figsize=(DW, 3.05))
    ax.set_xlim(0, 100); ax.set_ylim(0, 44); ax.axis('off')
    PAN = [('#EEF5EA', '#4F7A52'), ('#F1ECE2', '#8E6440'), ('#EEF5EA', '#4F7A52'), ('#F1ECE2', '#8E6440')]
    xs = [0.5, 25.5, 50.5, 75.5]; w = 24.0
    heads = ['(1) Spoken utterance', '(2) Model and decision', '(3) Explanation', '(4) Evaluation']
    def rbox(x, y, bw, bh, fc, ec, lw=0.8, ls='-'):
        ax.add_patch(FancyBboxPatch((x, y), bw, bh, boxstyle='round,pad=0,rounding_size=0.8', facecolor=fc, edgecolor=ec, linewidth=lw, linestyle=ls))
    def t(x, y, s, fs=6.2, wt='normal', ha='center', va='center', c=TEXT, st='normal'):
        ax.text(x, y, s, fontsize=fs, fontweight=wt, ha=ha, va=va, color=c, style=st, linespacing=1.2)
    for (fc, ec), x, h in zip(PAN, xs, heads):
        rbox(x, 0.5, w, 43.0, fc, ec, lw=0.9)
        t(x + w / 2, 41.0, h, fs=7.0, wt='bold', c=ec)
    for x in xs[1:]:
        ax.add_patch(FancyArrowPatch((x - 1.3, 22), (x + 0.2, 22), arrowstyle='-|>', mutation_scale=9, lw=1.0, color='#4B3B34'))
    # (1) utterance: waveform + two channels
    xx = np.linspace(2.5, 22.5, 400)
    env = np.exp(-((xx - 9) / 3.2) ** 2) + 0.75 * np.exp(-((xx - 17) / 2.6) ** 2)
    ax.plot(xx, 33 + 2.6 * env * np.sin(xx * 9.0), color='#355F3B', lw=0.7)
    t(12.5, 28.6, '"I can\'t believe you did that!"', fs=6.0, st='italic')
    rbox(2.0, 15.0, 9.8, 11.0, 'white', '#4F7A52'); rbox(13.2, 15.0, 9.8, 11.0, 'white', '#8E6440')
    t(6.9, 23.8, 'How it is\nsaid', fs=5.6, wt='bold', c='#355F3B'); t(6.9, 18.6, 'pitch, energy,\ntiming, voice\nquality', fs=5.0)
    t(18.1, 23.8, 'What is\nsaid', fs=5.6, wt='bold', c='#8E6440'); t(18.1, 18.6, 'transcript\nwords (manual\nor ASR)', fs=5.0)
    t(12.5, 9.4, 'In scope: acoustic\nsignal, alone or with\nits transcript', fs=5.4, wt='bold')
    t(12.5, 3.4, 'Not in scope: written text,\ntranscript only, sung material', fs=5.0, st='italic', c='#6B5642')
    # (2) model
    for k, (lab, y) in enumerate([('Acoustic model\n(descriptors, spectro-\ngrams, encoders)', 31.0), ('Speech–transcript\nmodel (audio + text)', 22.5), ('Audio-language model\n(label + rationale)', 14.5)]):
        rbox(27.0, y - 3.4, 21.0, 6.8, 'white', '#8E6440', lw=0.7); t(37.5, y, lab, fs=5.2)
    rbox(30.0, 2.5, 15.0, 6.0, '#8E6440', '#8E6440'); t(37.5, 5.5, 'Emotion decision\ne.g., angry', fs=5.4, wt='bold', c='white')
    # (3) explanation
    t(62.5, 38.7, 'Coded on D1–D4:', fs=5.2, wt='bold', c='#355F3B')
    t(62.5, 34.4, 'D1 Explanation–model relationship\nD2 Temporal resolution\nD3 Explained target\nD4 Explanation method', fs=4.6, c='#355F3B')
    ex = [('Feature ranking', 29.5), ('Time segment', 25.0), ('T–F region', 20.5), ('Word weights', 16.0), ('Verbal rationale', 11.5), ('Audible example', 7.0)]
    for lab, y in ex:
        rbox(52.5, y - 1.8, 20.0, 3.6, 'white', '#4F7A52', lw=0.6); t(53.6, y, lab, fs=5.1, ha='left')
    # mini glyphs
    for k, v in enumerate([3.2, 2.4, 1.6, 0.9]):
        ax.add_patch(Rectangle((66.2, 30.0 + k * 0.0), 0, 0))
        ax.add_patch(Rectangle((66.5 + k * 1.4, 28.2), 1.0, v * 0.65, color='#4F7A52'))
    ax.add_patch(Rectangle((66.5, 24.3), 5.4, 1.4, facecolor='none', edgecolor='#8E6440', lw=0.5)); ax.add_patch(Rectangle((68.5, 24.3), 1.6, 1.4, color='#C39A6B'))
    ax.add_patch(Rectangle((66.5, 19.5), 5.4, 2.0, facecolor='#EEF5EA', edgecolor='#8E6440', lw=0.5)); ax.add_patch(Rectangle((67.9, 20.0), 1.8, 1.0, color='#355F3B'))
    t(69.2, 16.0, 'believe', fs=4.9, wt='bold', c='#8E6440')
    t(62.5, 2.6, 'Speech information:\nacoustic or lexical', fs=5.0, st='italic', c='#355F3B')
    # (4) evaluation
    rbox(77.5, 26.0, 20.0, 11.0, 'white', '#4F7A52', lw=0.7)
    t(87.5, 34.3, 'Recognition', fs=6.0, wt='bold', c='#355F3B'); t(87.5, 30.0, 'accuracy, UA, F1\non a stated protocol', fs=5.2)
    rbox(77.5, 5.0, 20.0, 18.5, 'white', '#8E6440', lw=0.7)
    t(87.5, 20.6, 'Explanation', fs=6.0, wt='bold', c='#8E6440')
    t(87.5, 12.8, 'decision fidelity\nrobustness, stability\nhuman evaluation\nrationale grounding', fs=5.2)
    t(87.5, 2.6, 'Assessed separately', fs=5.1, st='italic', c='#6B5642')
    return save(fig, 'fig_concept.pdf')

def build_all(S, XN):
    return [concept(), prisma_fig(S, XN), taxonomy(), years(), rq1(), rq2(), methods(), rq3(), rq4_eval(), rq4_data(), agenda()]


if __name__ == '__main__':
    for p in build_all(S, XN):
        print('saved', p)
