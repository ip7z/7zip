/* 7zAlloc.h -- Allocation functions
2023-03-04 : Igor Pavlov : Public domain */

#ifndef ZIP7_INC_7Z_ALLOC_H
#define ZIP7_INC_7Z_ALLOC_H

#include "7zTypes.h"

EXTERN_C_BEGIN

void *SzAlloc(ISzAllocPtr p, size_t size);
/* Allocate num * size bytes via alloc, returning NULL if the
   multiplication would overflow size_t. Header-inline so that
   bundles which do not link 7zAlloc.c can still use it. */
Z7_FORCE_INLINE
void *SzAllocArray(ISzAllocPtr alloc, size_t num, size_t size)
{
  if (size != 0 && num > SIZE_MAX / size)
    return NULL;
  return ISzAlloc_Alloc(alloc, num * size);
}
void SzFree(ISzAllocPtr p, void *address);

void *SzAllocTemp(ISzAllocPtr p, size_t size);
void SzFreeTemp(ISzAllocPtr p, void *address);

EXTERN_C_END

#endif
