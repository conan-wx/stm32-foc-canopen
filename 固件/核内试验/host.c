#include "sil.h"
#include <stdio.h>
int main(void){sil_run();return fwrite(&sil_result,1,sizeof sil_result,stdout)==sizeof sil_result?0:1;}
