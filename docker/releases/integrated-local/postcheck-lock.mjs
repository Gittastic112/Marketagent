import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { closeSync, constants, fstatSync, openSync, readFileSync, unlinkSync, writeFileSync } from "node:fs";

function regularOwner(path) {
  let file;
  try {
    file=openSync(path,constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK);
    const stat=fstatSync(file);
    if(!stat.isFile() || stat.size>150) return null;
    return {device:stat.dev,inode:stat.ino,text:readFileSync(file,"utf8")};
  } catch(err) {
    if(["ENOENT","EISDIR","ELOOP"].includes(err.code)) return null;
    throw err;
  } finally { if(file!==undefined) closeSync(file); }
}

export function acquirePostcheckLock(path) {
  // The installer's mkdir and this exclusive create contend on the same name.
  // Keep the descriptor open so a concurrent replacement cannot reuse its inode.
  let fd;
  try { fd=openSync(path,"wx",0o600); }
  catch(err) {
    if(err.code!=="EEXIST") throw err;
    const owner=regularOwner(path);
    const pid=owner && /^Marketagent postcheck pid=(\d+) token=[a-f0-9-]+\n$/.exec(owner.text)?.[1];
    if(pid) throw new Error("A postcheck is in progress (PID "+pid+"). After a hard interruption, confirm that PID has exited and the same regular-file marker remains, then remove only "+path+" and retry.");
    if(owner) throw new Error("A regular-file marker is in progress or was interrupted before its owner was recorded. Inspect local postcheck processes and confirm the same marker is abandoned before removing only "+path+" and retrying.");
    throw new Error("Maintenance or another postcheck is in progress. Retry after it completes. Inspect an interrupted installer's directory before recovery.");
  }
  const stat=fstatSync(fd), text="Marketagent postcheck pid="+process.pid+" token="+randomUUID()+"\n";
  const owns=()=>{
    const owner=regularOwner(path);
    return owner?.device===stat.dev && owner.inode===stat.ino && owner.text===text;
  };
  try { writeFileSync(fd,text); }
  catch(err) {
    try {
      const owner=regularOwner(path);
      if(owner?.device===stat.dev && owner.inode===stat.ino) unlinkSync(path);
    } finally { closeSync(fd); }
    throw err;
  }
  let closed=false;
  return {
    assertHeld(){ assert.ok(!closed && owns(),"Postcheck lock ownership changed. Retry after the current operation finishes."); },
    release(){
      if(closed)return;
      closed=true;
      try { if(owns()) unlinkSync(path); }
      finally { closeSync(fd); }
    }
  };
}
