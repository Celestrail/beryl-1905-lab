"""PC-side Frida capture: spawn com.nokia.wifi, hook its native HTTP stack
(HttpURLConnection - the layer that fires every *_app.cgi writer with the
Dalvik/2.1.0 UA), log every request + response to capture_apk_http.log."""
import frida, time, os

AGENT = r"""
'use strict';
(function() {
  function ts(){ return new Date().toTimeString().slice(0,8); }
  function sendline(s){ send({type:'http', data: s}); }
  var WeakHashMap = Java.use('java.util.WeakHashMap');
  var BAOS = Java.use('java.io.ByteArrayOutputStream');
  var Str = Java.use('java.lang.String');
  var connUrl, connMeth, connHdr, connBody;

  function respStr(baos){
    try { return Str.$new(baos.toByteArray(), 'UTF-8').toString().substring(0, 1200); }
    catch(e){ return '(resp read err)'; }
  }

  Java.perform(function(){
    var URL = Java.use('java.net.URL');
    var HUC = Java.use('java.net.HttpURLConnection');
    connUrl  = WeakHashMap.$new();
    connMeth = WeakHashMap.$new();
    connHdr  = WeakHashMap.$new();
    connBody = WeakHashMap.$new();

    var urlOrig = URL.openConnection;
    URL.openConnection.implementation = function(){
      var c = urlOrig();
      try {
        var u = this.toString();
        connUrl.put(c, u);
        connMeth.put(c, 'GET');
        connHdr.put(c, '');
        connBody.put(c, BAOS.$new());
        sendline(ts() + ' OPEN ' + u);
      } catch(e){}
      return c;
    };

    var setM = HUC.setRequestMethod;
    HUC.setRequestMethod.implementation = function(m){
      try { connMeth.put(this, m); } catch(e){}
      return setM(m);
    };

    var setP = HUC.setRequestProperty.overload('java.lang.String','java.lang.String');
    HUC.setRequestProperty.overload('java.lang.String','java.lang.String').implementation = function(k,v){
      try {
        var cur = connHdr.get(this);
        connHdr.put(this, (cur===null?'':cur) + k + '=' + v + '; ');
      } catch(e){}
      return setP(k, v);
    };
    var addP = HUC.addRequestProperty.overload('java.lang.String','java.lang.String');
    HUC.addRequestProperty.overload('java.lang.String','java.lang.String').implementation = function(k,v){
      try {
        var cur = connHdr.get(this);
        connHdr.put(this, (cur===null?'':cur) + k + '=' + v + '; ');
      } catch(e){}
      return addP(k, v);
    };

    // wrap the output stream: capture POST bytes before they go over the wire
    var getOutOrig = HUC.getOutputStream;
    HUC.getOutputStream.implementation = function(){
      var real = getOutOrig();
      try {
        var FO = Java.use('java.io.FilterOutputStream');
        var wo = FO.$new(real);
        var baos = connBody.get(this);
        var woB = wo.write.overload('[B','int','int');
        wo.write.overload('[B','int','int').implementation = function(b,s,e){
          var n = e - s;
          try {
            if (baos !== null && n > 0) {
              var arr = []; for (var i = 0; i < n; i++) arr.push(b[s+i] & 0xff);
              baos.writeBytes(Java.array('byte', arr), 0, arr.length);
            }
          } catch(e2){}
          return woB(b, s, e);
        };
        var woI = wo.write.overload('int');
        wo.write.overload('int').implementation = function(b){
          try {
            if (baos !== null) {
              baos.write(b & 0xff);
            }
          } catch(e2){}
          return woI(b);
        };
        real = wo;
      } catch(e){}
      return real;
    };

    // wrap the input stream: capture response (capped) + log full request on read
    var getInOrig = HUC.getInputStream;
    HUC.getInputStream.implementation = function(){
      var real = getInOrig();
      try {
        var u = connUrl.get(this);
        var m = connMeth.get(this);
        var h = connHdr.get(this);
        var bodySrc = connBody.get(this);
        var bodyStr = '';
        if (bodySrc !== null) bodyStr = respStr(bodySrc);
        var code = 0;
        try { code = this.getResponseCode(); } catch(e){}
        sendline(ts() + ' REQ ' + m + ' ' + u + ' code=' + code);
        if (bodyStr) sendline(ts() + '   BODY: ' + bodyStr.substring(0, 4000));
        if (h) sendline(ts() + '   HDRS: ' + h.substring(0, 800));

        var FIS = Java.use('java.io.FilterInputStream');
        var cap = BAOS.$new();
        var fi = FIS.$new(real);
        var fiB = fi.read.overload('[B','int','int');
        fi.read.overload('[B','int','int').implementation = function(b,s,e){
          var n = fiB(b, s, e);
          try {
            if (n > 0) {
              var arr = [];
              for (var i = 0; i < n && cap.size() < 1024; i++) arr.push(b[s+i] & 0xff);
              if (arr.length) cap.writeBytes(Java.array('byte', arr), 0, arr.length);
            } else if (n < 0) {
              sendline(ts() + '   RESP-BODY(' + cap.size() + '): ' + respStr(cap));
            }
          } catch(e2){}
          return n;
        };
        var fiI = fi.read.overload();
        fi.read.overload().implementation = function(){
          var c = fiI();
          try {
            if (c >= 0) { if (cap.size() < 1024) cap.write(c & 0xff); }
            else { sendline(ts() + '   RESP-BODY(' + cap.size() + '): ' + respStr(cap)); }
          } catch(e2){}
          return c;
        };
        real = fi;
      } catch(e){
        sendline(ts() + ' RESP-WRAP-ERR ' + e);
      }
      return real;
    };

    // OkHttp fallback (if the app routes some traffic through it)
    try {
      var OkCall = Java.use('okhttp3.Call');
      var exOrig = OkCall.execute;
      OkCall.execute.implementation = function(){
        try {
          var r = this.request();
          sendline(ts() + ' OKHTTP ' + r.method() + ' ' + r.url());
        } catch(e){}
        return exOrig();
      };
      var enqOrig = OkCall.enqueue;
      OkCall.enqueue.implementation = function(cb){
        try {
          var r = this.request();
          sendline(ts() + ' OKHTTP-ASYNC ' + r.method() + ' ' + r.url());
        } catch(e){}
        return enqOrig(cb);
      };
      sendline('INFO okhttp3 hooks installed');
    } catch(e) {
      sendline('INFO no okhttp3 (HttpURLConnection path is the CGI layer)');
    }
    sendline('INFO HttpURLConnection hooks installed at ' + ts());
  });
})();
"""

LOG = "capture_apk_http.log"
def main():
    import os, sys
    if os.environ.get("USE_TCP") == "1":
        dm = frida.get_device_manager()
        dev = dm.add_remote_device("127.0.0.1:27042")
        print("using TCP transport 127.0.0.1:27042")
    else:
        dev = frida.get_usb_device(timeout=30)
    on_message = None
    # Find a running com.nokia.wifi -> attach; otherwise spawn
    pid = None
    for attempt in range(5):
        try:
            for p in dev.enumerate_processes():
                if "nokia.wifi" in p.name:
                    pid = p.pid
                    print("found app pid:", pid)
                    break
            break
        except Exception as e:
            print("enumerate fail (%d): %s" % (attempt + 1, str(e)[:80]))
            time.sleep(2)
    if pid is None:
        pid = dev.spawn(["com.nokia.wifi"])
        print("spawned pid:", pid)
    spawned = False
    if pid is None:
        print("no running com.nokia.wifi -> spawning")
        pid = dev.spawn(["com.nokia.wifi"])
        spawned = True
    session = dev.attach(pid)
    print("attached to pid", pid)
    script = session.create_script(AGENT)
    def on_message(message, data):
        if message.get("type") == "send":
            d = message["data"]
            txt = d.get("data") if isinstance(d, dict) else str(d)
            if txt:
                with open(LOG, "a", encoding="utf-8") as f:
                    f.write(txt + "\n")
                print(txt[:200])
        elif message.get("type") == "error":
            print("AGENT ERROR:", (message.get("stack") or message.get("description"))[:300])
    script.on("message", on_message)
    script.load()
    if spawned:
        dev.resume(pid)
        print("== frida SPAWN pid=%d ; drive the app, capture -> %s ; Ctrl+C stops ==" % (pid, LOG))
    else:
        print("== frida ATTACHED pid=%d ; drive the app, capture -> %s ; Ctrl+C stops ==" % (pid, LOG))
    with open(LOG, "a", encoding="utf-8") as f:
        f.write("\n===== session %s pid=%d =====\n" % (time.strftime("%H:%M:%S"), pid))
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("stopping")
        try:
            session.detach()
        except Exception:
            pass

if __name__ == "__main__":
    main()
