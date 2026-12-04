// Troca de contexto própria (x86-64 SysV) para o PS5: swapcontext mata o app no PS5 (fiber_probe, 2026-12).
// Salva na pilha atual rbp, rbx, r12-r15, MXCSR e palavra de controle x87 (o que swapcontext preservava), guarda rsp,
// troca para a pilha de destino e restaura. Usada por plat_linux.h (STARFOX_PS5) e pela sonda ps5_port/tests/fiber_probe2.cpp.
#pragma once
#include <stdint.h>
#include <stddef.h>

extern "C" void sf_ctx_switch(void** salvar_sp, void* novo_sp);   // salva o contexto atual em *salvar_sp, retoma novo_sp
extern "C" void sf_ctx_trampolim();                              // 1ª entrada de uma fibra: chama r13(r12)

// .weak: o cabeçalho é incluído por vários .cpp; o ligador fica com uma cópia.
__asm__(
    ".text\n"
    ".weak sf_ctx_switch\n"
    ".type sf_ctx_switch,@function\n"
    ".p2align 4\n"
    "sf_ctx_switch:\n"
    "  pushq %rbp\n"
    "  pushq %rbx\n"
    "  pushq %r12\n"
    "  pushq %r13\n"
    "  pushq %r14\n"
    "  pushq %r15\n"
    "  subq $16, %rsp\n"
    "  stmxcsr 8(%rsp)\n"
    "  fnstcw (%rsp)\n"
    "  movq %rsp, (%rdi)\n"
    "  movq %rsi, %rsp\n"
    "  ldmxcsr 8(%rsp)\n"
    "  fldcw (%rsp)\n"
    "  addq $16, %rsp\n"
    "  popq %r15\n"
    "  popq %r14\n"
    "  popq %r13\n"
    "  popq %r12\n"
    "  popq %rbx\n"
    "  popq %rbp\n"
    "  ret\n"
    ".size sf_ctx_switch, .-sf_ctx_switch\n"
    ".weak sf_ctx_trampolim\n"
    ".type sf_ctx_trampolim,@function\n"
    ".p2align 4\n"
    "sf_ctx_trampolim:\n"
    "  movq %r12, %rdi\n"
    "  andq $-16, %rsp\n"
    "  callq *%r13\n"
    "  ud2\n"
    ".size sf_ctx_trampolim, .-sf_ctx_trampolim\n");

// Monta o quadro inicial no topo da pilha [base, base+tam): o 1º sf_ctx_switch para o sp devolvido entra em fn(arg)
// com a pilha alinhada como numa chamada normal. MXCSR/x87 iniciais = os do fio que cria a fibra (como getcontext).
inline void* sf_ctx_init(void* base, size_t tam, void (*fn)(void*), void* arg) {
    uint64_t* topo = (uint64_t*)(((uintptr_t)base + tam) & ~(uintptr_t)15);
    uint64_t* sp = topo - 10;   // 80 bytes: sp fica alinhado a 16
    uint32_t mxcsr;
    uint16_t cw;
    __asm__ volatile("stmxcsr %0" : "=m"(mxcsr));
    __asm__ volatile("fnstcw %0" : "=m"(cw));
    sp[0] = cw;                          // fldcw (%rsp)
    sp[1] = mxcsr;                       // ldmxcsr 8(%rsp)
    sp[2] = 0;                           // r15
    sp[3] = 0;                           // r14
    sp[4] = (uint64_t)(uintptr_t)fn;     // r13
    sp[5] = (uint64_t)(uintptr_t)arg;    // r12
    sp[6] = 0;                           // rbx
    sp[7] = 0;                           // rbp
    sp[8] = (uint64_t)(uintptr_t)&sf_ctx_trampolim;   // endereço de retorno do 1º ret
    sp[9] = 0;
    return sp;
}
