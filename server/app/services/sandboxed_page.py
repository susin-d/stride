"""Pages written by Eve — single responsibility: making them work in a sandbox without an origin."""

import re

# Without an origin the browser's storage throws an error. Pages that use it get one that lasts
# until they are loaded again.
_STORAGE_SCRIPT = """<script>(function(){function make(){var d={};return new Proxy({
getItem:function(k){return Object.prototype.hasOwnProperty.call(d,k)?d[k]:null},setItem:function(k,v){d[k]=String(v)},
removeItem:function(k){delete d[k]},clear:function(){d={}},key:function(i){return Object.keys(d)[i]||null}},{
get:function(t,k){return k==='length'?Object.keys(d).length:k in t?t[k]:d[k]},set:function(t,k,v){d[k]=String(v);return true},
deleteProperty:function(t,k){delete d[k];return true},ownKeys:function(){return Object.keys(d)},
getOwnPropertyDescriptor:function(t,k){return k in d?{value:d[k],enumerable:true,configurable:true}:undefined}})}
['localStorage','sessionStorage'].forEach(function(n){try{window[n]}catch(e){
Object.defineProperty(window,n,{value:make(),configurable:true})}})})()</script>"""
_HEAD_START = re.compile(r"<head(\s[^>]*)?>", re.IGNORECASE)
_DOCTYPE = re.compile(r"\s*<!doctype[^>]*>", re.IGNORECASE)


def with_page_storage(html: str) -> str:
    """Put the storage in front of the page's own scripts."""
    place = _HEAD_START.search(html) or _DOCTYPE.match(html)
    position = place.end() if place else 0
    return html[:position] + _STORAGE_SCRIPT + html[position:]
