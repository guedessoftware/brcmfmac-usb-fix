# SPDX-License-Identifier: ISC
KVER ?= $(shell uname -r)
KDIR ?= /usr/lib/modules/$(KVER)/build
ROOT := $(CURDIR)

.PHONY: all module test clean
all: test module
module:
	mkdir -p build/diag
	cp module/Makefile module/*.c module/*.h build/diag/
	$(MAKE) -C $(KDIR) M=$(ROOT)/build/diag W=1 modules
test:
	python3 -m unittest discover -s tests -v
clean:
	rm -rf build
