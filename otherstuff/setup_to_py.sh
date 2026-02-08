#!/bin/bash

input=$1
output=$2

if [ -z "$output" ];then
    echo "usage: $0 <input> <output.py>"
    exit 2
fi

tmp=$(mktemp)
tmp2=$(mktemp)

[ -e $output ];rm -f $output
echo "packet_bytes = [" >> $output

cat $input|while read -r line
do
    if echo $line|grep -E "^0000";then
        rm -f $tmp
    fi
    echo $line >> $tmp
    if echo $line|grep -E "^0070";then
        xxd -r $tmp $tmp2
        echo "    [" >> $output
        cat $tmp2 | xxd -i -c 16|tail -4 >> $output
        echo "    ]," >> $output
        echo $tmp
    fi

done < $input
echo "]" >> $output