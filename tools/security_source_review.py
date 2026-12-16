"""Conservative source review inventory. Reports locations without secret values."""
import ast
from pathlib import Path
import re
root=Path(__file__).resolve().parents[1]
paths=list((root/'backend/app').glob('*.py'))+list((root/'mobile/lib').glob('*.dart'))+list((root/'mobile/android/app/src').rglob('*.kt'))
findings=[]
for path in paths:
    source=path.read_text(encoding='utf-8')
    if path.suffix=='.py':
        for node in ast.walk(ast.parse(source)):
            if isinstance(node,ast.Call):
                name=ast.unparse(node.func)
                if name in ('eval','exec','compile','os.system','subprocess.Popen','subprocess.run'):
                    findings.append((str(path.relative_to(root)),node.lineno,name))
                if any(k.arg=='shell' and isinstance(k.value,ast.Constant) and k.value.value is True for k in node.keywords):
                    findings.append((str(path.relative_to(root)),node.lineno,'shell=True'))
            if isinstance(node,ast.JoinedStr) and re.search(r'\b(SELECT|INSERT|UPDATE|DELETE|DROP)\b',ast.unparse(node),re.I):
                findings.append((str(path.relative_to(root)),node.lineno,'dynamic SQL review'))
    else:
        for line,text in enumerate(source.splitlines(),1):
            if re.search(r'badCertificateCallback|TrustAll|ALLOW_ALL_HOSTNAME|setJavaScriptEnabled|Runtime\.getRuntime\(\)\.exec|Process\.run\(',text):
                findings.append((str(path.relative_to(root)),line,'unsafe API review'))
print('Source files reviewed:',len(paths),'review locations:',len(findings))
for finding in findings:
    print(*finding)
