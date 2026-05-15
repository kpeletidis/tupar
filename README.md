# tupar
Turbostat parser that extracts data for plotting.

## Introduction
Tupar is the implementation of an idea about having a way to selectively plot data from the very detailed output of the `turbostat` tool. The aim is to enable quick, visual identification of CPU performance issues as a first step towards further, in-depth, investigation.

The principles `tupar` is based on are the following:

1. Text is easier for the data producer (i.e. the performance monitor), graphics are easier for the data consumer (i.e. the human reader).
2. Instead of limiting the amount of data in the log file, extract only the necessary data.
3. Keep dependencies to a minimum.

