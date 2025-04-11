#!/bin/sh

#
# ing-reltid-relid-mapping.sh
#
# Extract the mapping of reltid to relid from the iirelation table 
# for a given database and output it in a format suitable 
# for use in the inglock script.
#

dbname=$1
output=$2

tmpfile=$(mktemp /tmp/iirelations_${dbname}.XXXXXX)
exec 3>"$tmpfile"
exec 4<"$tmpfile"
rm "$tmpfile"

sql $dbname <<EOF 1>&3 
select '$dbname' as dbname, reltid, reltidx, relid from iirelation\g
EOF

if [ ! -z $output ]; then
  cat <&4 | tee $output
else
  cat <&4
fi 

exec 3>&-
exec 4>&-
