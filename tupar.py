#!/usr/bin/env python3
# 
# Usage: tupar.py <input_file>
#
# Copyright (c) 2026 Kostas Peletidis. All rights reserved.
# Licensed under the BSD 3-Clause License.
# See LICENSE file in the project root for full license information.
import sys

### Global definitions
DATA_HDR_PATTERN = 'Avg_MHz'    #TODO: Move this to prep_data()
header_str = str()              #TODO: Move this to main()
ds_data = []  # List to store per-cpu data for each interval (strings)
              # intentionally declared global for easy access when tupar
              # is used as an imported module.

###
# Function to print a brief description of usage
###
def show_usage():
    print(f'Usage: {sys.argv[0]} <input_file> <attribute>')
    print('\nWhere:'
          '\ninput_file\t- the output of turbostat(8).'
          '\nattribute\t- the title (field) of a column e.g. "Avg_MHz".')


###
# Function to write a string to a file.
# Parameters:
# Input: fname - Name of the output file.
# Input: data - String to write.
# Returns: 0 upon success, non-zero otherwise.
###
def write_file(fname, data):
    status = -1
    if len(fname) == 0 or len(data) == 0:
        print('ERROR: Parameter cannot be empty string.')
        status = 1
    else:
        with open(fname, 'w', encoding="utf-8") as f:
            f.write(data)
            status = 0

    return status


###
# Function to read data from the input file into a buffer.
# The buffer is a list of lines of text.
# Each line of text is a list of strings.
# Parameters:
# Input: infile - The file containing the output of turbostat
# Returns: data - A list of strings (lines of text)
###
def read_data(infile):
    temp = str()
    data = list()

    try:
        with open(infile, 'r') as fp:
            temp = fp.read()
    except FileNotFoundError:
        print('Error: File not found')
        sys.exit(2)
    except PermissionError:
        print('Error: You do not have the necessary access permission')
        sys.exit(3)

    for line in temp.split('\n'):
        if line:
            data.append(line.split())
    return data


###
# Function to preprocess the turbostat data.
# If the data contains the system configuration in its beginning,
# it will be removed.
# If there are summary lines i.e. lines starting with a  '-',
# they will be moved to a separate list.
# Header lines, i.e. lines containing the names of the various fields
# will also be removed.
# The number of CPUs will be calculated and returned to the caller.
# Parameters:
# Input: data -  A list of lists of strings (each line is a list)
# Output: ts_data - A list of lists of strings (each line is a list)
#         sum_lines - A list of summary lines (each line is a list)
#         num_cpu - Number of CPUs found in ts_data
###
def prep_data(data):
    global header_str
    ts_data = list()  # [[str_list1], [str_list2], ...]
    sum_lines = list()  # [(index1, [str_list1]), (index2, [str_list2]), ...]
    num_cpu = 0

    # Remove the system configuration in the beginning, if present
    start_idx = 0
    for idx, line in enumerate(data):
        if DATA_HDR_PATTERN in line:
            start_idx = idx
            break
    header_str = data[start_idx]
    ##print('prep_data: header_str:', header_str)
    ts_data = data[start_idx:]

    # Move any summary lines to a separate list, filtering them out of
    # ts_data in a single pass (avoids repeated .index()/.remove() calls,
    # which are O(n) each and made the original loop O(n^2)).
    filtered = list()
    for idx, line in enumerate(ts_data):
        if line[0] == '-':
            sum_lines.append((idx, line))
        else:
            filtered.append(line)
    ts_data = filtered

    ##print('prep_data:', 'sum_lines:', sum_lines)

    # Find the number of CPUs. Count how many lines until the next header.
    # At this point the first element of ts_data is a header line.
    for i in range(1, len(ts_data)):
        if DATA_HDR_PATTERN not in ts_data[i]:
            continue
        break
    num_cpu = i - 1

    # Now that we know num_cpu we can remove the header lines in one pass
    ts_data = [line for line in ts_data if DATA_HDR_PATTERN not in line]

    # The input file may have been truncated mid-write (e.g. by a
    # monitoring tool tag stripped out of the last line, or the capture
    # was interrupted). In that case the very last measurement line won't
    # have a field count seen anywhere else in the data and can't be
    # parsed reliably. Drop it.
    # Note: turbostat legitimately varies the number of fields per line
    # (e.g. hyperthread sibling CPUs omit some columns), so we can't just
    # compare against the header's field count -- we compare against the
    # set of field counts actually seen elsewhere in the data.
    if ts_data:
        valid_lengths = {len(line) for line in ts_data[:-1]}
        if len(ts_data[-1]) not in valid_lengths:
            print('Warning: prep_data: Ignoring incomplete last line of input')
            ts_data.pop()

    return (ts_data, sum_lines, num_cpu)


###
# Function to parse a batch of turbostat lines.
# It is assumed that ts_lines doesn't include summary lines, i.e. lines
# with '-' characters, nor header lines.
# It is also assumed that the contents of ts_lines correspond to a
# measurement interval.
# The calling software needs to make sure of the above.
# Parameters:
# Input: ts_lines - A list of strings (lines of turbostat measurements)
# Input: num_cpu - The number of CPUs detected during data preparation
# Input: ds - Data store. A structure for storing per-cpu data
# Returns: ds - The data store with an interval's data appended
###
def parse_data(ts_lines, num_cpu, ds):
    global header_str
    cpu_idx = header_str.index('CPU')

    for line_idx, line in zip(range(len(ts_lines)), ts_lines):
        #print('line_idx, line:', line_idx, line)
        for field in range(len(line)):
            #print('ds[line[cpu_idx]', ds[int(line[cpu_idx])])
            ds[int(line[cpu_idx])][field].append(line[field])
    return ds


###
# Function to present attribute data in tabular form. The input data
# is a list of lists of numbers converted to strings.
# Parameters:
# Input: data - Data of a particular field for each CPU ([[str]])
# Returns: strout - The tabulated data as a string
###
def tabulate(data):
    temp = ''
    strout = ''

    # Convert columns to rows
    for row in list(zip(*data)):
        #Each column is a cpu, each line a point in time
        for elem in row:
            temp = temp + str(elem) + '\t'
        strout = strout + temp + '\n'
        temp = ''

    return strout


###
# Function to generate a gnuplot script that plots a heatmap.
# Parameters:
# Input: title - Title of the plot (str).
# Input: infile - Input data to be plotted by gnuplot (str).
# Input: outfile - Name of the file to store the generated plot image (str).
# Returns: data - The generated script as a string.
###
def generate_gnuplot(title, infile='ts_data', outfile='heatmap.png'):
    script = """#This is a generated file
set terminal pngcairo size 1200, 2000
set output '""" + outfile + """'
set yrange [ : ] reverse
set x2tics 10           # Only label every 10th column to save space
set xtics nomirror
set format x ""         # Hide bottom labels
set format x2 "%h"      # Integer format on top
set x2tics rotate by 90 # Rotate 90 deg to prevent overlap

set ytics 5             # Only label every 5th row (adjust as needed)
set format y "%h"       # Integer format

# Maintain Square Cells
set size ratio -1

set title """ + f'"{title}"' + """
set key off # Hide legend
set palette rgbformulae 33,13,10  # Standard rainbow-ish palette

# 6. Plot the matrix
plot '""" + infile + """' matrix with image notitle
    """

    return script


### Main function ###
# Parameters:
# Input: args - A list of command line arguments (sys.argv[1:])
# Returns: status - Zero upon success, non-zero if an error occurred
# Returns: data - List of per-CPU data for the requested field
###
def main(argv):
    # sum_lines = list of summary lines
    # ts_data = list of turbostat measurements (strings)
    global ds_data  #list to store per-cpu data for each interval (strings)
    data = []  # Data of the requested field for each CPU, to be returned
    field = ''  # The title of the data column to extract for each CPU
    field_idx = 0  # Index of the requested field in the header string
    num_cpu = 0
    status = 0

    ts_data = read_data(argv[0])
    ts_data, sum_lines, num_cpu = prep_data(ts_data)

    field = argv[1]
    if field in header_str:
        field_idx = header_str.index(field)
    else:
        print(f'{field} is not a valid field name')
        sys.exit(1)

    # Data store initialisation
    for i in range(num_cpu):
        ds_data.append([])
        for j in range(len(header_str)):
            ds_data[i].append([])

    # Process the data for one sampling interval at a time
    for i in range(0, len(ts_data), num_cpu):
        parse_data(ts_data[i:i+num_cpu], num_cpu, ds_data)

    # At this point all the data is loaded in a 3D array.
    # Extract the data of the requested attributes (i.e. field)
    for i in range(num_cpu):
        data.append(ds_data[i][field_idx])

    return (status, data)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        show_usage()
        sys.exit(1)

    status, data = main(sys.argv[1:])
    if status:
        print('Error while processing data')
        sys.exit(1)
    attribute = sys.argv[2]
    data_fname = sys.argv[1] + '_' + attribute + '.data'
    status = write_file(data_fname, tabulate(data))
    if status:
        ('Error writing output data')
        sys.exit(1)
    gplot_fname = sys.argv[1] + '_' + attribute + '.gnuplot'
    status = write_file(gplot_fname, generate_gnuplot(attribute, data_fname, gplot_fname + '.png'))

    sys.exit(status)

