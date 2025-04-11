#
# inglock.py - Analyze Ingres lockstat and logstat output files.
#
################################################################################
#
# Implementation of the ingperl script 'inglock'
#   https://ariel.its.unimelb.edu.au/~yuan/Ingres/lockstat.html
#
# Copyright 2025 "Teefleck"
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#

import argparse
import re

#
# parse_logstat: Parse lines from logstat output for user, session id and TX id 
#

def parse_logstat(logstat_lines):
    dataid = {}
    tran_id = {}
    current_id = None

    for line in logstat_lines:
        if "Database:" in line and "Status:" in line:
            m = re.search(r'Id: (.*?)\s+Database: \((.*?),', line)
            if m:
                dataid[m.group(1)] = m.group(2)

        elif "Database:" in line and "Tran_id:" in line:
            m = re.search(r'Tran_id: (.*?)\s+Database: (.*)', line)
            if m:
                tran_id[m.group(1)] = dataid.get(m.group(2), "")
                current_id = m.group(1)

        elif "Session:" in line:
            m = re.search(r'Session: (.*)', line)
            if m and current_id:
                tran_id[current_id] += "." + m.group(1)

        elif "User:" in line:
            m = re.search(r'<(.*?)>', line)
            if m and current_id:
                user = m.group(1)
                if "$" not in user:
                    tran_id[current_id] += "." + user
                else:
                    tran_id.pop(current_id, None)

    return tran_id

#
# parse_table_sql: Parse lines from sql monitor output for the following query:
# "select '$dbname' as dbname, reltid, reltidx, relid from iirelation"
#

def parse_table_sql(table_lines):
    tablist = {}
    for line in table_lines:
        parts = line.strip().replace(' ', '').split('|')
        if len(parts) == 6:
            dummy1, db, reltid, reltidx, relid,  dummy2 = parts
            key = db + ":" + reltid + "." + reltidx
            tablist[key] = relid
    return tablist

#
# parse_logstat: Parse lines from lockstat output for lock (wait) details 
#

def parse_lockstat(lockstat_lines, tran_id_map, tablist, opt_d=None):
    inLockList = False
    sessions=set()
    tables = set()
    locks_granted = {}
    locks_waiting = {}

    sessions_locking = {}
    sessions_waiting = {}

    print("\nLocks:")

    for prev_line, line, nxt_line in zip(lockstat_lines, lockstat_lines[1:], lockstat_lines[2:]):
        if "Locks by resource" in line:
            break
        if "Tran_id:" in line:
            line = line.strip() + " " + nxt_line
            inLockList = False
            m = re.search(r'Tran_id: (.*?)\s+R_llb:.*Status:(.*)', line)
            if m:
                tid, status = m.groups()
                if tid in tran_id_map:
                    parts = tran_id_map[tid].split('.')
                    if len(parts) == 3:
                        dbname, sid, user = parts
                        if opt_d and dbname != opt_d:
                            continue
                        print(f"\n\tDatabase: {dbname} User: {user} Session: {sid} Status: {status.strip()} TX: {tid}")
                        inLockList = True
            continue

        if inLockList and ("KEY(TABLE" in line or "KEY(PAGE" in line or "KEY(CONTROL" in line):
            table = None
            page = None
          
            m = re.search(r'Id:.*(Gr:.*?)KEY.*TABLE=\[(.*?),(.*?)\]', line)
            if m:
                gr, reltid, reltidx = m.groups()
                reltid = reltid.strip()
                reltidx = reltidx.strip()
                key = dbname + ":" + reltid + "." + reltidx
                table = tablist.get(key, f"relid:{reltid,reltidx}")
          
            m = re.search(r'Id:.*(Gr:.*?)KEY.*TABLE=\[(.*?),(.*?)\],PAGE=(.*?)\)', line)
            if m:
                gr, reltid, reltidx, page = m.groups()

            if table:
                gr_parts = gr.split()
                granted = gr_parts[1]
                requested = gr_parts[3]
                state = gr_parts[5]
                print(f"\t\tLOCK: Granted= {granted}, Requested= {requested}, State= {state}")
                print(f"\t\tRESSOURCE: Table= {table},  Page= {page}")
                print(f"\t\t\t{line}")

                resource = table+"."+page if page else table+".ALL"
                session = user+"."+sid
                
                tables.add(table)
                sessions.add(session)

                if state == "GR":
                    if resource not in locks_granted:
                        locks_granted[resource] = [] 
                    locks_granted[resource].append(session)
                    if session not in sessions_locking:
                        sessions_locking[session] = []
                    sessions_locking[session].append(resource)
                elif state == "WT":
                    if resource not in locks_waiting:
                        locks_waiting[resource] = [] 
                    locks_waiting[resource].append(session)
                    if session not in sessions_waiting:
                        sessions_waiting[session] = []
                    sessions_waiting[session].append(resource)

    return (sessions,tables,locks_granted,locks_waiting,sessions_locking,sessions_waiting)
    
#
# print_wait_lock_chain: recursevily print the wait-lock-chain for a session
#

def print_wait_lock_chain(session, level, sessions_waiting, locks_granted):
    indent = '\t'*(level+1)
    if session in sessions_waiting:
        print(f"{indent}Session {session} waits for ...")
        for r in sessions_waiting[session]:
            print(f"{indent}* ressource {r}, which is granted to ...")
            for s in locks_granted[r]:
                print(f"{indent}+ session {s} ...")
                print_wait_lock_chain(s,level+1,sessions_waiting,locks_granted)

#
# print_lock_info: print information about sessions, tables and locks ...
#

def print_lock_info(sessions,tables,locks_granted,locks_waiting,sessions_locking,sessions_waiting,add_implicit_table_lock_waits):
    if add_implicit_table_lock_waits == True:
        tables_waiting = set()
        for r in locks_waiting:
            tables_waiting.add(r.split('.')[0]) 
        for t in tables_waiting:
            if t+".ALL" in locks_granted:
                if t+".ALL" in locks_waiting:
                    locks_waiting[t+".ALL"] = locks_waiting[t+".ALL"] + locks_waiting[r]
                else: 
                    locks_waiting[t+".ALL"] = locks_waiting[r]

    print("\n\nLocks granted:")
    for resource, sessions in locks_granted.items():
        print(f"\t{resource}: {', '.join(sessions)}")
    
    print("\n\nLocks waiting:")
    for resource, sessions in locks_waiting.items():
        print(f"\t{resource}: {', '.join(sessions)}")

    print("\n\nWaits:")
    for resource in locks_waiting:
        if resource in locks_granted:
            print(f"\tLocks granted and waiting for {resource}: {', '.join(set(locks_granted[resource]) & set(locks_waiting[resource]))}")  

    print("\n\nWait-lock chains:")                
    for s in sessions_waiting:
        print(f"\n\tWait-lock chain for {s}:")
        print_wait_lock_chain(s,0,sessions_waiting,locks_granted)
    
    print("\n\nPotential wait-lock-cycles:")
    for resource, users in locks_waiting.items():
        if resource in locks_granted:
            for user in users:
                if user in locks_granted[resource]:
                    print(f"\tWAITING {resource}: {user}")
                    print(f"\t\tGRANTED {locks_granted[resource]}")
                    break
    print("\n\n.")

#
# main:
#

def main():
    parser = argparse.ArgumentParser(description="INGLOCK - Analyze Ingres lockstat and logstat output files.")
    parser.add_argument("--logstat", required=True, help="Path to logstat output file")
    parser.add_argument("--lockstat", required=True, help="Path to lockstat output file")
    parser.add_argument("--tablesql", 
                        required=True, 
                        help="Path to table mapping file (SQL 'select '$dbname' as dbname, reltid, reltidx, relid from iirelation' output)")
    parser.add_argument("-d", "--database", help="Filter by database name")
    args = parser.parse_args()

    print(f"# logstat from '{args.logstat}' ...")
    with open(args.logstat) as f:
        logstat_lines = f.readlines()

    print(f"# lockstat from '{args.lockstat}' ...")
    with open(args.lockstat) as f:
        lockstat_lines = f.readlines()

    print(f"# relations from '{args.tablesql}' ...")
    with open(args.tablesql) as f:
        tablesql_lines = f.readlines()

    tran_id_map = parse_logstat(logstat_lines)
    print(f"# no. of transactions: {len(tran_id_map)}")
    
    tablist = parse_table_sql(tablesql_lines)
    print(f"# no. of relations: {len(tablist)}")
    
    sessions,tables,locks_granted,locks_waiting,sessions_locking,sessions_waiting = parse_lockstat(lockstat_lines, tran_id_map, tablist, args.database)
    print(f"\n# no. of sessions: {len(sessions)}")
    print(f"# no. of sessions waiting: {len(sessions_waiting)}")
    print(f"# no. of lock waits: {len(locks_waiting)}")

    print_lock_info(sessions,tables,locks_granted,locks_waiting,sessions_locking,sessions_waiting,False)

if __name__ == "__main__":
    main()

