"""Narrow, build-time wide-number adapter for the three pure VisiLang force functions."""
import json
import re


def generate(canonical):
    funcs=json.loads(canonical)['functions']
    names={f['id']['value']:f['display_name'] for f in funcs}
    if list(names.values())!=['attraction','differential','orion_force']:
        raise ValueError('force functions')
    def ident(v):
        if not re.fullmatch(r's[0-9]+',v):raise ValueError('symbol')
        return v
    def emit(node):
        kind=node['kind']
        if kind=='ValueRef':return ident(node['symbol']['value'])
        if kind=='Swizzle' and node['components'] in ('x','y','z'):
            return emit(node['base'])+'['+str('xyz'.index(node['components']))+']'
        if kind=='Unary' and node['operator']=='-' and node['type']['kind']=='f32':
            return '(-'+emit(node['operand'])+')'
        if kind in ('Intrinsic','Call'):
            fn=names[node['function']['value']] if kind=='Call' else {'dot':'dot','sqrt':'Math.sqrt'}[node['name']]
            return fn+'('+','.join(map(emit,node['arguments']))+')'
        if kind=='Binary':
            a=emit(node['left'])
            b=emit(node['right'])
            op=node['operator']
            key=(node['left']['type']['kind'],op,node['right']['type']['kind'])
            if key in [('f32','*','f32'),('f32','/','f32')]:
                return '('+a+op+b+')'
            fn={('vec3','+','vec3'):'add',('vec3','-','vec3'):'sub',('vec3','*','f32'):'scale'}[key]
            return fn+'('+a+','+b+')'
        raise ValueError(kind)
    lines=['// Generated from orion.ir. JS Number widens f32 arithmetic for long integrations.']
    for fn in funcs:
        params=','.join(ident(p['id']['value']) for p in fn['parameters'])
        lines.append('function '+fn['display_name']+'('+params+'){')
        for stmt in fn['body']:
            if stmt['effects']:raise ValueError('effects')
            if stmt['kind']=='Return':prefix='return '
            elif stmt['kind']=='Let':prefix='const '+ident(stmt['symbol']['id']['value'])+'='
            else:raise ValueError('statement')
            lines.append(' '+prefix+emit(stmt['value']))
        lines.append('}')
    return '\n'.join(lines)+'\n'
