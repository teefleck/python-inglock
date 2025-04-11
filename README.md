# inglock.py

## Analyze Ingres lockstat and logstat output files

This is an implementation based on ideas from  ingperl script [inglock](https://ariel.its.unimelb.edu.au/~yuan/Ingres/lockstat.html) by Gajendra Jain.

Use this script to analyze lockstat and logstat output files from [Ingres](https://www.actian.com/databases/ingres/) databases.
It extracts information about sessions, transactions, locks and potential wait-lock-cycles.
The script takes three input files: logstat output, lockstat output and a table mapping file (SQL output of 'select '$dbname' as dbname, reltid, reltidx, relid from iirelation').
It also supports filtering by database name.
The output includes details about locks granted and waiting, wait-lock chains and potential wait-lock-cycles.
Make sure to have Python 3 installed and run the script with the appropriate arguments.

## Example usage

   ```
   python inglock.py --logstat logstat_output.txt --lockstat lockstat_output.txt --tablesql table_mapping.txt -d mydatabase
   ```

   Extract the mapping of reltid to relid from the iirelation table for the given database by running the **ing-reltid-relid-mapping.sh** script:
   
   ```
   ./ing-reltid-relid-mapping.sh mydatabase table_mapping.txt
   ```

