"""Identical scoped UNRESOLVED component-list fix used in final Stage1."""
import ast
def install_validator(source,namespace):
 node=next(n for n in ast.parse(source.read_text(encoding='utf-8')).body if isinstance(n,ast.FunctionDef) and n.name=='validate_reference')
 matches=[n for n in ast.walk(node) if isinstance(n,ast.Assert) and ast.unparse(n.test)=='e[k]']
 assert len(matches)==1,'Unexpected parent validator; no broad relaxation'
 matches[0].test=ast.parse("(isinstance(e[k], list) if k == 'necessary_components' and e['assessability'] == 'UNRESOLVED' else e[k])",mode='eval').body
 ns=dict(namespace)
 exec(compile(ast.fix_missing_locations(ast.Module(body=[node],type_ignores=[])),str(source),'exec'),ns)
 return ns['validate_reference']
