/* sample_big.c —— 由 gen_big_c.py 生成的规模测试样例（中文仅在注释中，词法上完全合法） */
// 目标：验证词法分析器在约千行输入下零错误

int main()
{
    int total = 0;

/* ---- 第 001 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_001(int base_001, int limit_001)
{
    int sum_001 = 0;            // 10 进制整型
    int step_001 = 0x01;   // 16 进制整型（值随段落变化）
    double ratio_001 = 0.75;    // 双精度常量
    double sci_001 = 2.500000e-03;      // 带指数的双精度常量
    char *tag_001 = "chunk 001 ok";
    int idx_001;
    for (idx_001 = 0; idx_001 < limit_001; idx_001++)
    {
        if (idx_001 % 2 == 0 && base_001 >= 10)   /* 取模与逻辑与 */
        {
            sum_001 = sum_001 + idx_001 * step_001;
        }
        else
        {
            sum_001 -= idx_001;
        }
    }
    while (sum_001 > limit_001)
    {
        sum_001 = sum_001 / 2;
    }
    if (sum_001 <= 0 || ratio_001 != 0.0)
    {
        sum_001 = (sum_001 << 1) ^ 0xFF;          // 扩展操作符
        sum_001 += step_001;
    }
    return sum_001;
}

    total = total + compute_001(2, 6);


/* ---- 第 002 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_002(int base_002, int limit_002)
{
    int sum_002 = 0;            // 10 进制整型
    int step_002 = 0x02;   // 16 进制整型（值随段落变化）
    double ratio_002 = 1.25;    // 双精度常量
    double sci_002 = 3.750000e-03;      // 带指数的双精度常量
    char *tag_002 = "chunk 002 ok";
    int idx_002;
    for (idx_002 = 0; idx_002 < limit_002; idx_002++)
    {
        if (idx_002 % 2 == 0 && base_002 >= 10)   /* 取模与逻辑与 */
        {
            sum_002 = sum_002 + idx_002 * step_002;
        }
        else
        {
            sum_002 -= idx_002;
        }
    }
    while (sum_002 > limit_002)
    {
        sum_002 = sum_002 / 2;
    }
    if (sum_002 <= 0 || ratio_002 != 0.0)
    {
        sum_002 = (sum_002 << 1) ^ 0xFF;          // 扩展操作符
        sum_002 += step_002;
    }
    return sum_002;
}

    total = total + compute_002(3, 7);


/* ---- 第 003 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_003(int base_003, int limit_003)
{
    int sum_003 = 0;            // 10 进制整型
    int step_003 = 0x03;   // 16 进制整型（值随段落变化）
    double ratio_003 = 1.75;    // 双精度常量
    double sci_003 = 5.000000e-03;      // 带指数的双精度常量
    char *tag_003 = "chunk 003 ok";
    int idx_003;
    for (idx_003 = 0; idx_003 < limit_003; idx_003++)
    {
        if (idx_003 % 2 == 0 && base_003 >= 10)   /* 取模与逻辑与 */
        {
            sum_003 = sum_003 + idx_003 * step_003;
        }
        else
        {
            sum_003 -= idx_003;
        }
    }
    while (sum_003 > limit_003)
    {
        sum_003 = sum_003 / 2;
    }
    if (sum_003 <= 0 || ratio_003 != 0.0)
    {
        sum_003 = (sum_003 << 1) ^ 0xFF;          // 扩展操作符
        sum_003 += step_003;
    }
    return sum_003;
}

    total = total + compute_003(4, 8);


/* ---- 第 004 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_004(int base_004, int limit_004)
{
    int sum_004 = 0;            // 10 进制整型
    int step_004 = 0x04;   // 16 进制整型（值随段落变化）
    double ratio_004 = 2.25;    // 双精度常量
    double sci_004 = 6.250000e-03;      // 带指数的双精度常量
    char *tag_004 = "chunk 004 ok";
    int idx_004;
    for (idx_004 = 0; idx_004 < limit_004; idx_004++)
    {
        if (idx_004 % 2 == 0 && base_004 >= 10)   /* 取模与逻辑与 */
        {
            sum_004 = sum_004 + idx_004 * step_004;
        }
        else
        {
            sum_004 -= idx_004;
        }
    }
    while (sum_004 > limit_004)
    {
        sum_004 = sum_004 / 2;
    }
    if (sum_004 <= 0 || ratio_004 != 0.0)
    {
        sum_004 = (sum_004 << 1) ^ 0xFF;          // 扩展操作符
        sum_004 += step_004;
    }
    return sum_004;
}

    total = total + compute_004(5, 9);


/* ---- 第 005 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_005(int base_005, int limit_005)
{
    int sum_005 = 0;            // 10 进制整型
    int step_005 = 0x05;   // 16 进制整型（值随段落变化）
    double ratio_005 = 2.75;    // 双精度常量
    double sci_005 = 7.500000e-03;      // 带指数的双精度常量
    char *tag_005 = "chunk 005 ok";
    int idx_005;
    for (idx_005 = 0; idx_005 < limit_005; idx_005++)
    {
        if (idx_005 % 2 == 0 && base_005 >= 10)   /* 取模与逻辑与 */
        {
            sum_005 = sum_005 + idx_005 * step_005;
        }
        else
        {
            sum_005 -= idx_005;
        }
    }
    while (sum_005 > limit_005)
    {
        sum_005 = sum_005 / 2;
    }
    if (sum_005 <= 0 || ratio_005 != 0.0)
    {
        sum_005 = (sum_005 << 1) ^ 0xFF;          // 扩展操作符
        sum_005 += step_005;
    }
    return sum_005;
}

    total = total + compute_005(6, 10);


/* ---- 第 006 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_006(int base_006, int limit_006)
{
    int sum_006 = 0;            // 10 进制整型
    int step_006 = 0x06;   // 16 进制整型（值随段落变化）
    double ratio_006 = 3.25;    // 双精度常量
    double sci_006 = 8.750000e-03;      // 带指数的双精度常量
    char *tag_006 = "chunk 006 ok";
    int idx_006;
    for (idx_006 = 0; idx_006 < limit_006; idx_006++)
    {
        if (idx_006 % 2 == 0 && base_006 >= 10)   /* 取模与逻辑与 */
        {
            sum_006 = sum_006 + idx_006 * step_006;
        }
        else
        {
            sum_006 -= idx_006;
        }
    }
    while (sum_006 > limit_006)
    {
        sum_006 = sum_006 / 2;
    }
    if (sum_006 <= 0 || ratio_006 != 0.0)
    {
        sum_006 = (sum_006 << 1) ^ 0xFF;          // 扩展操作符
        sum_006 += step_006;
    }
    return sum_006;
}

    total = total + compute_006(7, 11);


/* ---- 第 007 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_007(int base_007, int limit_007)
{
    int sum_007 = 0;            // 10 进制整型
    int step_007 = 0x07;   // 16 进制整型（值随段落变化）
    double ratio_007 = 3.75;    // 双精度常量
    double sci_007 = 1.000000e-02;      // 带指数的双精度常量
    char *tag_007 = "chunk 007 ok";
    int idx_007;
    for (idx_007 = 0; idx_007 < limit_007; idx_007++)
    {
        if (idx_007 % 2 == 0 && base_007 >= 10)   /* 取模与逻辑与 */
        {
            sum_007 = sum_007 + idx_007 * step_007;
        }
        else
        {
            sum_007 -= idx_007;
        }
    }
    while (sum_007 > limit_007)
    {
        sum_007 = sum_007 / 2;
    }
    if (sum_007 <= 0 || ratio_007 != 0.0)
    {
        sum_007 = (sum_007 << 1) ^ 0xFF;          // 扩展操作符
        sum_007 += step_007;
    }
    return sum_007;
}

    total = total + compute_007(8, 12);


/* ---- 第 008 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_008(int base_008, int limit_008)
{
    int sum_008 = 0;            // 10 进制整型
    int step_008 = 0x08;   // 16 进制整型（值随段落变化）
    double ratio_008 = 4.25;    // 双精度常量
    double sci_008 = 1.250000e-03;      // 带指数的双精度常量
    char *tag_008 = "chunk 008 ok";
    int idx_008;
    for (idx_008 = 0; idx_008 < limit_008; idx_008++)
    {
        if (idx_008 % 2 == 0 && base_008 >= 10)   /* 取模与逻辑与 */
        {
            sum_008 = sum_008 + idx_008 * step_008;
        }
        else
        {
            sum_008 -= idx_008;
        }
    }
    while (sum_008 > limit_008)
    {
        sum_008 = sum_008 / 2;
    }
    if (sum_008 <= 0 || ratio_008 != 0.0)
    {
        sum_008 = (sum_008 << 1) ^ 0xFF;          // 扩展操作符
        sum_008 += step_008;
    }
    return sum_008;
}

    total = total + compute_008(9, 13);


/* ---- 第 009 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_009(int base_009, int limit_009)
{
    int sum_009 = 0;            // 10 进制整型
    int step_009 = 0x09;   // 16 进制整型（值随段落变化）
    double ratio_009 = 4.75;    // 双精度常量
    double sci_009 = 2.500000e-03;      // 带指数的双精度常量
    char *tag_009 = "chunk 009 ok";
    int idx_009;
    for (idx_009 = 0; idx_009 < limit_009; idx_009++)
    {
        if (idx_009 % 2 == 0 && base_009 >= 10)   /* 取模与逻辑与 */
        {
            sum_009 = sum_009 + idx_009 * step_009;
        }
        else
        {
            sum_009 -= idx_009;
        }
    }
    while (sum_009 > limit_009)
    {
        sum_009 = sum_009 / 2;
    }
    if (sum_009 <= 0 || ratio_009 != 0.0)
    {
        sum_009 = (sum_009 << 1) ^ 0xFF;          // 扩展操作符
        sum_009 += step_009;
    }
    return sum_009;
}

    total = total + compute_009(10, 14);


/* ---- 第 010 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_010(int base_010, int limit_010)
{
    int sum_010 = 0;            // 10 进制整型
    int step_010 = 0x0A;   // 16 进制整型（值随段落变化）
    double ratio_010 = 5.25;    // 双精度常量
    double sci_010 = 3.750000e-03;      // 带指数的双精度常量
    char *tag_010 = "chunk 010 ok";
    int idx_010;
    for (idx_010 = 0; idx_010 < limit_010; idx_010++)
    {
        if (idx_010 % 2 == 0 && base_010 >= 10)   /* 取模与逻辑与 */
        {
            sum_010 = sum_010 + idx_010 * step_010;
        }
        else
        {
            sum_010 -= idx_010;
        }
    }
    while (sum_010 > limit_010)
    {
        sum_010 = sum_010 / 2;
    }
    if (sum_010 <= 0 || ratio_010 != 0.0)
    {
        sum_010 = (sum_010 << 1) ^ 0xFF;          // 扩展操作符
        sum_010 += step_010;
    }
    return sum_010;
}

    total = total + compute_010(11, 15);


/* ---- 第 011 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_011(int base_011, int limit_011)
{
    int sum_011 = 0;            // 10 进制整型
    int step_011 = 0x0B;   // 16 进制整型（值随段落变化）
    double ratio_011 = 5.75;    // 双精度常量
    double sci_011 = 5.000000e-03;      // 带指数的双精度常量
    char *tag_011 = "chunk 011 ok";
    int idx_011;
    for (idx_011 = 0; idx_011 < limit_011; idx_011++)
    {
        if (idx_011 % 2 == 0 && base_011 >= 10)   /* 取模与逻辑与 */
        {
            sum_011 = sum_011 + idx_011 * step_011;
        }
        else
        {
            sum_011 -= idx_011;
        }
    }
    while (sum_011 > limit_011)
    {
        sum_011 = sum_011 / 2;
    }
    if (sum_011 <= 0 || ratio_011 != 0.0)
    {
        sum_011 = (sum_011 << 1) ^ 0xFF;          // 扩展操作符
        sum_011 += step_011;
    }
    return sum_011;
}

    total = total + compute_011(12, 16);


/* ---- 第 012 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_012(int base_012, int limit_012)
{
    int sum_012 = 0;            // 10 进制整型
    int step_012 = 0x0C;   // 16 进制整型（值随段落变化）
    double ratio_012 = 6.25;    // 双精度常量
    double sci_012 = 6.250000e-03;      // 带指数的双精度常量
    char *tag_012 = "chunk 012 ok";
    int idx_012;
    for (idx_012 = 0; idx_012 < limit_012; idx_012++)
    {
        if (idx_012 % 2 == 0 && base_012 >= 10)   /* 取模与逻辑与 */
        {
            sum_012 = sum_012 + idx_012 * step_012;
        }
        else
        {
            sum_012 -= idx_012;
        }
    }
    while (sum_012 > limit_012)
    {
        sum_012 = sum_012 / 2;
    }
    if (sum_012 <= 0 || ratio_012 != 0.0)
    {
        sum_012 = (sum_012 << 1) ^ 0xFF;          // 扩展操作符
        sum_012 += step_012;
    }
    return sum_012;
}

    total = total + compute_012(13, 17);


/* ---- 第 013 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_013(int base_013, int limit_013)
{
    int sum_013 = 0;            // 10 进制整型
    int step_013 = 0x0D;   // 16 进制整型（值随段落变化）
    double ratio_013 = 6.75;    // 双精度常量
    double sci_013 = 7.500000e-03;      // 带指数的双精度常量
    char *tag_013 = "chunk 013 ok";
    int idx_013;
    for (idx_013 = 0; idx_013 < limit_013; idx_013++)
    {
        if (idx_013 % 2 == 0 && base_013 >= 10)   /* 取模与逻辑与 */
        {
            sum_013 = sum_013 + idx_013 * step_013;
        }
        else
        {
            sum_013 -= idx_013;
        }
    }
    while (sum_013 > limit_013)
    {
        sum_013 = sum_013 / 2;
    }
    if (sum_013 <= 0 || ratio_013 != 0.0)
    {
        sum_013 = (sum_013 << 1) ^ 0xFF;          // 扩展操作符
        sum_013 += step_013;
    }
    return sum_013;
}

    total = total + compute_013(14, 18);


/* ---- 第 014 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_014(int base_014, int limit_014)
{
    int sum_014 = 0;            // 10 进制整型
    int step_014 = 0x0E;   // 16 进制整型（值随段落变化）
    double ratio_014 = 7.25;    // 双精度常量
    double sci_014 = 8.750000e-03;      // 带指数的双精度常量
    char *tag_014 = "chunk 014 ok";
    int idx_014;
    for (idx_014 = 0; idx_014 < limit_014; idx_014++)
    {
        if (idx_014 % 2 == 0 && base_014 >= 10)   /* 取模与逻辑与 */
        {
            sum_014 = sum_014 + idx_014 * step_014;
        }
        else
        {
            sum_014 -= idx_014;
        }
    }
    while (sum_014 > limit_014)
    {
        sum_014 = sum_014 / 2;
    }
    if (sum_014 <= 0 || ratio_014 != 0.0)
    {
        sum_014 = (sum_014 << 1) ^ 0xFF;          // 扩展操作符
        sum_014 += step_014;
    }
    return sum_014;
}

    total = total + compute_014(15, 19);


/* ---- 第 015 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_015(int base_015, int limit_015)
{
    int sum_015 = 0;            // 10 进制整型
    int step_015 = 0x0F;   // 16 进制整型（值随段落变化）
    double ratio_015 = 7.75;    // 双精度常量
    double sci_015 = 1.000000e-02;      // 带指数的双精度常量
    char *tag_015 = "chunk 015 ok";
    int idx_015;
    for (idx_015 = 0; idx_015 < limit_015; idx_015++)
    {
        if (idx_015 % 2 == 0 && base_015 >= 10)   /* 取模与逻辑与 */
        {
            sum_015 = sum_015 + idx_015 * step_015;
        }
        else
        {
            sum_015 -= idx_015;
        }
    }
    while (sum_015 > limit_015)
    {
        sum_015 = sum_015 / 2;
    }
    if (sum_015 <= 0 || ratio_015 != 0.0)
    {
        sum_015 = (sum_015 << 1) ^ 0xFF;          // 扩展操作符
        sum_015 += step_015;
    }
    return sum_015;
}

    total = total + compute_015(16, 20);


/* ---- 第 016 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_016(int base_016, int limit_016)
{
    int sum_016 = 0;            // 10 进制整型
    int step_016 = 0x10;   // 16 进制整型（值随段落变化）
    double ratio_016 = 8.25;    // 双精度常量
    double sci_016 = 1.250000e-03;      // 带指数的双精度常量
    char *tag_016 = "chunk 016 ok";
    int idx_016;
    for (idx_016 = 0; idx_016 < limit_016; idx_016++)
    {
        if (idx_016 % 2 == 0 && base_016 >= 10)   /* 取模与逻辑与 */
        {
            sum_016 = sum_016 + idx_016 * step_016;
        }
        else
        {
            sum_016 -= idx_016;
        }
    }
    while (sum_016 > limit_016)
    {
        sum_016 = sum_016 / 2;
    }
    if (sum_016 <= 0 || ratio_016 != 0.0)
    {
        sum_016 = (sum_016 << 1) ^ 0xFF;          // 扩展操作符
        sum_016 += step_016;
    }
    return sum_016;
}

    total = total + compute_016(17, 21);


/* ---- 第 017 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_017(int base_017, int limit_017)
{
    int sum_017 = 0;            // 10 进制整型
    int step_017 = 0x11;   // 16 进制整型（值随段落变化）
    double ratio_017 = 8.75;    // 双精度常量
    double sci_017 = 2.500000e-03;      // 带指数的双精度常量
    char *tag_017 = "chunk 017 ok";
    int idx_017;
    for (idx_017 = 0; idx_017 < limit_017; idx_017++)
    {
        if (idx_017 % 2 == 0 && base_017 >= 10)   /* 取模与逻辑与 */
        {
            sum_017 = sum_017 + idx_017 * step_017;
        }
        else
        {
            sum_017 -= idx_017;
        }
    }
    while (sum_017 > limit_017)
    {
        sum_017 = sum_017 / 2;
    }
    if (sum_017 <= 0 || ratio_017 != 0.0)
    {
        sum_017 = (sum_017 << 1) ^ 0xFF;          // 扩展操作符
        sum_017 += step_017;
    }
    return sum_017;
}

    total = total + compute_017(18, 22);


/* ---- 第 018 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_018(int base_018, int limit_018)
{
    int sum_018 = 0;            // 10 进制整型
    int step_018 = 0x12;   // 16 进制整型（值随段落变化）
    double ratio_018 = 9.25;    // 双精度常量
    double sci_018 = 3.750000e-03;      // 带指数的双精度常量
    char *tag_018 = "chunk 018 ok";
    int idx_018;
    for (idx_018 = 0; idx_018 < limit_018; idx_018++)
    {
        if (idx_018 % 2 == 0 && base_018 >= 10)   /* 取模与逻辑与 */
        {
            sum_018 = sum_018 + idx_018 * step_018;
        }
        else
        {
            sum_018 -= idx_018;
        }
    }
    while (sum_018 > limit_018)
    {
        sum_018 = sum_018 / 2;
    }
    if (sum_018 <= 0 || ratio_018 != 0.0)
    {
        sum_018 = (sum_018 << 1) ^ 0xFF;          // 扩展操作符
        sum_018 += step_018;
    }
    return sum_018;
}

    total = total + compute_018(19, 23);


/* ---- 第 019 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_019(int base_019, int limit_019)
{
    int sum_019 = 0;            // 10 进制整型
    int step_019 = 0x13;   // 16 进制整型（值随段落变化）
    double ratio_019 = 9.75;    // 双精度常量
    double sci_019 = 5.000000e-03;      // 带指数的双精度常量
    char *tag_019 = "chunk 019 ok";
    int idx_019;
    for (idx_019 = 0; idx_019 < limit_019; idx_019++)
    {
        if (idx_019 % 2 == 0 && base_019 >= 10)   /* 取模与逻辑与 */
        {
            sum_019 = sum_019 + idx_019 * step_019;
        }
        else
        {
            sum_019 -= idx_019;
        }
    }
    while (sum_019 > limit_019)
    {
        sum_019 = sum_019 / 2;
    }
    if (sum_019 <= 0 || ratio_019 != 0.0)
    {
        sum_019 = (sum_019 << 1) ^ 0xFF;          // 扩展操作符
        sum_019 += step_019;
    }
    return sum_019;
}

    total = total + compute_019(20, 24);


/* ---- 第 020 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_020(int base_020, int limit_020)
{
    int sum_020 = 0;            // 10 进制整型
    int step_020 = 0x14;   // 16 进制整型（值随段落变化）
    double ratio_020 = 10.25;    // 双精度常量
    double sci_020 = 6.250000e-03;      // 带指数的双精度常量
    char *tag_020 = "chunk 020 ok";
    int idx_020;
    for (idx_020 = 0; idx_020 < limit_020; idx_020++)
    {
        if (idx_020 % 2 == 0 && base_020 >= 10)   /* 取模与逻辑与 */
        {
            sum_020 = sum_020 + idx_020 * step_020;
        }
        else
        {
            sum_020 -= idx_020;
        }
    }
    while (sum_020 > limit_020)
    {
        sum_020 = sum_020 / 2;
    }
    if (sum_020 <= 0 || ratio_020 != 0.0)
    {
        sum_020 = (sum_020 << 1) ^ 0xFF;          // 扩展操作符
        sum_020 += step_020;
    }
    return sum_020;
}

    total = total + compute_020(21, 25);

    /* 每 20 段打一条日志 */
    char *log_020 = "checkpoint 020";


/* ---- 第 021 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_021(int base_021, int limit_021)
{
    int sum_021 = 0;            // 10 进制整型
    int step_021 = 0x15;   // 16 进制整型（值随段落变化）
    double ratio_021 = 10.75;    // 双精度常量
    double sci_021 = 7.500000e-03;      // 带指数的双精度常量
    char *tag_021 = "chunk 021 ok";
    int idx_021;
    for (idx_021 = 0; idx_021 < limit_021; idx_021++)
    {
        if (idx_021 % 2 == 0 && base_021 >= 10)   /* 取模与逻辑与 */
        {
            sum_021 = sum_021 + idx_021 * step_021;
        }
        else
        {
            sum_021 -= idx_021;
        }
    }
    while (sum_021 > limit_021)
    {
        sum_021 = sum_021 / 2;
    }
    if (sum_021 <= 0 || ratio_021 != 0.0)
    {
        sum_021 = (sum_021 << 1) ^ 0xFF;          // 扩展操作符
        sum_021 += step_021;
    }
    return sum_021;
}

    total = total + compute_021(22, 26);


/* ---- 第 022 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_022(int base_022, int limit_022)
{
    int sum_022 = 0;            // 10 进制整型
    int step_022 = 0x16;   // 16 进制整型（值随段落变化）
    double ratio_022 = 11.25;    // 双精度常量
    double sci_022 = 8.750000e-03;      // 带指数的双精度常量
    char *tag_022 = "chunk 022 ok";
    int idx_022;
    for (idx_022 = 0; idx_022 < limit_022; idx_022++)
    {
        if (idx_022 % 2 == 0 && base_022 >= 10)   /* 取模与逻辑与 */
        {
            sum_022 = sum_022 + idx_022 * step_022;
        }
        else
        {
            sum_022 -= idx_022;
        }
    }
    while (sum_022 > limit_022)
    {
        sum_022 = sum_022 / 2;
    }
    if (sum_022 <= 0 || ratio_022 != 0.0)
    {
        sum_022 = (sum_022 << 1) ^ 0xFF;          // 扩展操作符
        sum_022 += step_022;
    }
    return sum_022;
}

    total = total + compute_022(23, 27);


/* ---- 第 023 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_023(int base_023, int limit_023)
{
    int sum_023 = 0;            // 10 进制整型
    int step_023 = 0x17;   // 16 进制整型（值随段落变化）
    double ratio_023 = 11.75;    // 双精度常量
    double sci_023 = 1.000000e-02;      // 带指数的双精度常量
    char *tag_023 = "chunk 023 ok";
    int idx_023;
    for (idx_023 = 0; idx_023 < limit_023; idx_023++)
    {
        if (idx_023 % 2 == 0 && base_023 >= 10)   /* 取模与逻辑与 */
        {
            sum_023 = sum_023 + idx_023 * step_023;
        }
        else
        {
            sum_023 -= idx_023;
        }
    }
    while (sum_023 > limit_023)
    {
        sum_023 = sum_023 / 2;
    }
    if (sum_023 <= 0 || ratio_023 != 0.0)
    {
        sum_023 = (sum_023 << 1) ^ 0xFF;          // 扩展操作符
        sum_023 += step_023;
    }
    return sum_023;
}

    total = total + compute_023(24, 28);


/* ---- 第 024 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_024(int base_024, int limit_024)
{
    int sum_024 = 0;            // 10 进制整型
    int step_024 = 0x18;   // 16 进制整型（值随段落变化）
    double ratio_024 = 12.25;    // 双精度常量
    double sci_024 = 1.250000e-03;      // 带指数的双精度常量
    char *tag_024 = "chunk 024 ok";
    int idx_024;
    for (idx_024 = 0; idx_024 < limit_024; idx_024++)
    {
        if (idx_024 % 2 == 0 && base_024 >= 10)   /* 取模与逻辑与 */
        {
            sum_024 = sum_024 + idx_024 * step_024;
        }
        else
        {
            sum_024 -= idx_024;
        }
    }
    while (sum_024 > limit_024)
    {
        sum_024 = sum_024 / 2;
    }
    if (sum_024 <= 0 || ratio_024 != 0.0)
    {
        sum_024 = (sum_024 << 1) ^ 0xFF;          // 扩展操作符
        sum_024 += step_024;
    }
    return sum_024;
}

    total = total + compute_024(25, 29);


/* ---- 第 025 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_025(int base_025, int limit_025)
{
    int sum_025 = 0;            // 10 进制整型
    int step_025 = 0x19;   // 16 进制整型（值随段落变化）
    double ratio_025 = 12.75;    // 双精度常量
    double sci_025 = 2.500000e-03;      // 带指数的双精度常量
    char *tag_025 = "chunk 025 ok";
    int idx_025;
    for (idx_025 = 0; idx_025 < limit_025; idx_025++)
    {
        if (idx_025 % 2 == 0 && base_025 >= 10)   /* 取模与逻辑与 */
        {
            sum_025 = sum_025 + idx_025 * step_025;
        }
        else
        {
            sum_025 -= idx_025;
        }
    }
    while (sum_025 > limit_025)
    {
        sum_025 = sum_025 / 2;
    }
    if (sum_025 <= 0 || ratio_025 != 0.0)
    {
        sum_025 = (sum_025 << 1) ^ 0xFF;          // 扩展操作符
        sum_025 += step_025;
    }
    return sum_025;
}

    total = total + compute_025(26, 30);


/* ---- 第 026 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_026(int base_026, int limit_026)
{
    int sum_026 = 0;            // 10 进制整型
    int step_026 = 0x1A;   // 16 进制整型（值随段落变化）
    double ratio_026 = 13.25;    // 双精度常量
    double sci_026 = 3.750000e-03;      // 带指数的双精度常量
    char *tag_026 = "chunk 026 ok";
    int idx_026;
    for (idx_026 = 0; idx_026 < limit_026; idx_026++)
    {
        if (idx_026 % 2 == 0 && base_026 >= 10)   /* 取模与逻辑与 */
        {
            sum_026 = sum_026 + idx_026 * step_026;
        }
        else
        {
            sum_026 -= idx_026;
        }
    }
    while (sum_026 > limit_026)
    {
        sum_026 = sum_026 / 2;
    }
    if (sum_026 <= 0 || ratio_026 != 0.0)
    {
        sum_026 = (sum_026 << 1) ^ 0xFF;          // 扩展操作符
        sum_026 += step_026;
    }
    return sum_026;
}

    total = total + compute_026(27, 31);


/* ---- 第 027 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_027(int base_027, int limit_027)
{
    int sum_027 = 0;            // 10 进制整型
    int step_027 = 0x1B;   // 16 进制整型（值随段落变化）
    double ratio_027 = 13.75;    // 双精度常量
    double sci_027 = 5.000000e-03;      // 带指数的双精度常量
    char *tag_027 = "chunk 027 ok";
    int idx_027;
    for (idx_027 = 0; idx_027 < limit_027; idx_027++)
    {
        if (idx_027 % 2 == 0 && base_027 >= 10)   /* 取模与逻辑与 */
        {
            sum_027 = sum_027 + idx_027 * step_027;
        }
        else
        {
            sum_027 -= idx_027;
        }
    }
    while (sum_027 > limit_027)
    {
        sum_027 = sum_027 / 2;
    }
    if (sum_027 <= 0 || ratio_027 != 0.0)
    {
        sum_027 = (sum_027 << 1) ^ 0xFF;          // 扩展操作符
        sum_027 += step_027;
    }
    return sum_027;
}

    total = total + compute_027(28, 32);


/* ---- 第 028 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_028(int base_028, int limit_028)
{
    int sum_028 = 0;            // 10 进制整型
    int step_028 = 0x1C;   // 16 进制整型（值随段落变化）
    double ratio_028 = 14.25;    // 双精度常量
    double sci_028 = 6.250000e-03;      // 带指数的双精度常量
    char *tag_028 = "chunk 028 ok";
    int idx_028;
    for (idx_028 = 0; idx_028 < limit_028; idx_028++)
    {
        if (idx_028 % 2 == 0 && base_028 >= 10)   /* 取模与逻辑与 */
        {
            sum_028 = sum_028 + idx_028 * step_028;
        }
        else
        {
            sum_028 -= idx_028;
        }
    }
    while (sum_028 > limit_028)
    {
        sum_028 = sum_028 / 2;
    }
    if (sum_028 <= 0 || ratio_028 != 0.0)
    {
        sum_028 = (sum_028 << 1) ^ 0xFF;          // 扩展操作符
        sum_028 += step_028;
    }
    return sum_028;
}

    total = total + compute_028(29, 33);


/* ---- 第 029 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_029(int base_029, int limit_029)
{
    int sum_029 = 0;            // 10 进制整型
    int step_029 = 0x1D;   // 16 进制整型（值随段落变化）
    double ratio_029 = 14.75;    // 双精度常量
    double sci_029 = 7.500000e-03;      // 带指数的双精度常量
    char *tag_029 = "chunk 029 ok";
    int idx_029;
    for (idx_029 = 0; idx_029 < limit_029; idx_029++)
    {
        if (idx_029 % 2 == 0 && base_029 >= 10)   /* 取模与逻辑与 */
        {
            sum_029 = sum_029 + idx_029 * step_029;
        }
        else
        {
            sum_029 -= idx_029;
        }
    }
    while (sum_029 > limit_029)
    {
        sum_029 = sum_029 / 2;
    }
    if (sum_029 <= 0 || ratio_029 != 0.0)
    {
        sum_029 = (sum_029 << 1) ^ 0xFF;          // 扩展操作符
        sum_029 += step_029;
    }
    return sum_029;
}

    total = total + compute_029(30, 34);


/* ---- 第 030 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_030(int base_030, int limit_030)
{
    int sum_030 = 0;            // 10 进制整型
    int step_030 = 0x1E;   // 16 进制整型（值随段落变化）
    double ratio_030 = 15.25;    // 双精度常量
    double sci_030 = 8.750000e-03;      // 带指数的双精度常量
    char *tag_030 = "chunk 030 ok";
    int idx_030;
    for (idx_030 = 0; idx_030 < limit_030; idx_030++)
    {
        if (idx_030 % 2 == 0 && base_030 >= 10)   /* 取模与逻辑与 */
        {
            sum_030 = sum_030 + idx_030 * step_030;
        }
        else
        {
            sum_030 -= idx_030;
        }
    }
    while (sum_030 > limit_030)
    {
        sum_030 = sum_030 / 2;
    }
    if (sum_030 <= 0 || ratio_030 != 0.0)
    {
        sum_030 = (sum_030 << 1) ^ 0xFF;          // 扩展操作符
        sum_030 += step_030;
    }
    return sum_030;
}

    total = total + compute_030(31, 5);


/* ---- 第 031 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_031(int base_031, int limit_031)
{
    int sum_031 = 0;            // 10 进制整型
    int step_031 = 0x1F;   // 16 进制整型（值随段落变化）
    double ratio_031 = 15.75;    // 双精度常量
    double sci_031 = 1.000000e-02;      // 带指数的双精度常量
    char *tag_031 = "chunk 031 ok";
    int idx_031;
    for (idx_031 = 0; idx_031 < limit_031; idx_031++)
    {
        if (idx_031 % 2 == 0 && base_031 >= 10)   /* 取模与逻辑与 */
        {
            sum_031 = sum_031 + idx_031 * step_031;
        }
        else
        {
            sum_031 -= idx_031;
        }
    }
    while (sum_031 > limit_031)
    {
        sum_031 = sum_031 / 2;
    }
    if (sum_031 <= 0 || ratio_031 != 0.0)
    {
        sum_031 = (sum_031 << 1) ^ 0xFF;          // 扩展操作符
        sum_031 += step_031;
    }
    return sum_031;
}

    total = total + compute_031(32, 6);


/* ---- 第 032 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_032(int base_032, int limit_032)
{
    int sum_032 = 0;            // 10 进制整型
    int step_032 = 0x20;   // 16 进制整型（值随段落变化）
    double ratio_032 = 16.25;    // 双精度常量
    double sci_032 = 1.250000e-03;      // 带指数的双精度常量
    char *tag_032 = "chunk 032 ok";
    int idx_032;
    for (idx_032 = 0; idx_032 < limit_032; idx_032++)
    {
        if (idx_032 % 2 == 0 && base_032 >= 10)   /* 取模与逻辑与 */
        {
            sum_032 = sum_032 + idx_032 * step_032;
        }
        else
        {
            sum_032 -= idx_032;
        }
    }
    while (sum_032 > limit_032)
    {
        sum_032 = sum_032 / 2;
    }
    if (sum_032 <= 0 || ratio_032 != 0.0)
    {
        sum_032 = (sum_032 << 1) ^ 0xFF;          // 扩展操作符
        sum_032 += step_032;
    }
    return sum_032;
}

    total = total + compute_032(33, 7);


/* ---- 第 033 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_033(int base_033, int limit_033)
{
    int sum_033 = 0;            // 10 进制整型
    int step_033 = 0x21;   // 16 进制整型（值随段落变化）
    double ratio_033 = 16.75;    // 双精度常量
    double sci_033 = 2.500000e-03;      // 带指数的双精度常量
    char *tag_033 = "chunk 033 ok";
    int idx_033;
    for (idx_033 = 0; idx_033 < limit_033; idx_033++)
    {
        if (idx_033 % 2 == 0 && base_033 >= 10)   /* 取模与逻辑与 */
        {
            sum_033 = sum_033 + idx_033 * step_033;
        }
        else
        {
            sum_033 -= idx_033;
        }
    }
    while (sum_033 > limit_033)
    {
        sum_033 = sum_033 / 2;
    }
    if (sum_033 <= 0 || ratio_033 != 0.0)
    {
        sum_033 = (sum_033 << 1) ^ 0xFF;          // 扩展操作符
        sum_033 += step_033;
    }
    return sum_033;
}

    total = total + compute_033(34, 8);


/* ---- 第 034 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_034(int base_034, int limit_034)
{
    int sum_034 = 0;            // 10 进制整型
    int step_034 = 0x22;   // 16 进制整型（值随段落变化）
    double ratio_034 = 17.25;    // 双精度常量
    double sci_034 = 3.750000e-03;      // 带指数的双精度常量
    char *tag_034 = "chunk 034 ok";
    int idx_034;
    for (idx_034 = 0; idx_034 < limit_034; idx_034++)
    {
        if (idx_034 % 2 == 0 && base_034 >= 10)   /* 取模与逻辑与 */
        {
            sum_034 = sum_034 + idx_034 * step_034;
        }
        else
        {
            sum_034 -= idx_034;
        }
    }
    while (sum_034 > limit_034)
    {
        sum_034 = sum_034 / 2;
    }
    if (sum_034 <= 0 || ratio_034 != 0.0)
    {
        sum_034 = (sum_034 << 1) ^ 0xFF;          // 扩展操作符
        sum_034 += step_034;
    }
    return sum_034;
}

    total = total + compute_034(35, 9);


/* ---- 第 035 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_035(int base_035, int limit_035)
{
    int sum_035 = 0;            // 10 进制整型
    int step_035 = 0x23;   // 16 进制整型（值随段落变化）
    double ratio_035 = 17.75;    // 双精度常量
    double sci_035 = 5.000000e-03;      // 带指数的双精度常量
    char *tag_035 = "chunk 035 ok";
    int idx_035;
    for (idx_035 = 0; idx_035 < limit_035; idx_035++)
    {
        if (idx_035 % 2 == 0 && base_035 >= 10)   /* 取模与逻辑与 */
        {
            sum_035 = sum_035 + idx_035 * step_035;
        }
        else
        {
            sum_035 -= idx_035;
        }
    }
    while (sum_035 > limit_035)
    {
        sum_035 = sum_035 / 2;
    }
    if (sum_035 <= 0 || ratio_035 != 0.0)
    {
        sum_035 = (sum_035 << 1) ^ 0xFF;          // 扩展操作符
        sum_035 += step_035;
    }
    return sum_035;
}

    total = total + compute_035(36, 10);


/* ---- 第 036 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_036(int base_036, int limit_036)
{
    int sum_036 = 0;            // 10 进制整型
    int step_036 = 0x24;   // 16 进制整型（值随段落变化）
    double ratio_036 = 18.25;    // 双精度常量
    double sci_036 = 6.250000e-03;      // 带指数的双精度常量
    char *tag_036 = "chunk 036 ok";
    int idx_036;
    for (idx_036 = 0; idx_036 < limit_036; idx_036++)
    {
        if (idx_036 % 2 == 0 && base_036 >= 10)   /* 取模与逻辑与 */
        {
            sum_036 = sum_036 + idx_036 * step_036;
        }
        else
        {
            sum_036 -= idx_036;
        }
    }
    while (sum_036 > limit_036)
    {
        sum_036 = sum_036 / 2;
    }
    if (sum_036 <= 0 || ratio_036 != 0.0)
    {
        sum_036 = (sum_036 << 1) ^ 0xFF;          // 扩展操作符
        sum_036 += step_036;
    }
    return sum_036;
}

    total = total + compute_036(37, 11);


/* ---- 第 037 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_037(int base_037, int limit_037)
{
    int sum_037 = 0;            // 10 进制整型
    int step_037 = 0x25;   // 16 进制整型（值随段落变化）
    double ratio_037 = 0.25;    // 双精度常量
    double sci_037 = 7.500000e-03;      // 带指数的双精度常量
    char *tag_037 = "chunk 037 ok";
    int idx_037;
    for (idx_037 = 0; idx_037 < limit_037; idx_037++)
    {
        if (idx_037 % 2 == 0 && base_037 >= 10)   /* 取模与逻辑与 */
        {
            sum_037 = sum_037 + idx_037 * step_037;
        }
        else
        {
            sum_037 -= idx_037;
        }
    }
    while (sum_037 > limit_037)
    {
        sum_037 = sum_037 / 2;
    }
    if (sum_037 <= 0 || ratio_037 != 0.0)
    {
        sum_037 = (sum_037 << 1) ^ 0xFF;          // 扩展操作符
        sum_037 += step_037;
    }
    return sum_037;
}

    total = total + compute_037(38, 12);


/* ---- 第 038 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_038(int base_038, int limit_038)
{
    int sum_038 = 0;            // 10 进制整型
    int step_038 = 0x26;   // 16 进制整型（值随段落变化）
    double ratio_038 = 0.75;    // 双精度常量
    double sci_038 = 8.750000e-03;      // 带指数的双精度常量
    char *tag_038 = "chunk 038 ok";
    int idx_038;
    for (idx_038 = 0; idx_038 < limit_038; idx_038++)
    {
        if (idx_038 % 2 == 0 && base_038 >= 10)   /* 取模与逻辑与 */
        {
            sum_038 = sum_038 + idx_038 * step_038;
        }
        else
        {
            sum_038 -= idx_038;
        }
    }
    while (sum_038 > limit_038)
    {
        sum_038 = sum_038 / 2;
    }
    if (sum_038 <= 0 || ratio_038 != 0.0)
    {
        sum_038 = (sum_038 << 1) ^ 0xFF;          // 扩展操作符
        sum_038 += step_038;
    }
    return sum_038;
}

    total = total + compute_038(39, 13);


/* ---- 第 039 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_039(int base_039, int limit_039)
{
    int sum_039 = 0;            // 10 进制整型
    int step_039 = 0x27;   // 16 进制整型（值随段落变化）
    double ratio_039 = 1.25;    // 双精度常量
    double sci_039 = 1.000000e-02;      // 带指数的双精度常量
    char *tag_039 = "chunk 039 ok";
    int idx_039;
    for (idx_039 = 0; idx_039 < limit_039; idx_039++)
    {
        if (idx_039 % 2 == 0 && base_039 >= 10)   /* 取模与逻辑与 */
        {
            sum_039 = sum_039 + idx_039 * step_039;
        }
        else
        {
            sum_039 -= idx_039;
        }
    }
    while (sum_039 > limit_039)
    {
        sum_039 = sum_039 / 2;
    }
    if (sum_039 <= 0 || ratio_039 != 0.0)
    {
        sum_039 = (sum_039 << 1) ^ 0xFF;          // 扩展操作符
        sum_039 += step_039;
    }
    return sum_039;
}

    total = total + compute_039(40, 14);


/* ---- 第 040 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_040(int base_040, int limit_040)
{
    int sum_040 = 0;            // 10 进制整型
    int step_040 = 0x28;   // 16 进制整型（值随段落变化）
    double ratio_040 = 1.75;    // 双精度常量
    double sci_040 = 1.250000e-03;      // 带指数的双精度常量
    char *tag_040 = "chunk 040 ok";
    int idx_040;
    for (idx_040 = 0; idx_040 < limit_040; idx_040++)
    {
        if (idx_040 % 2 == 0 && base_040 >= 10)   /* 取模与逻辑与 */
        {
            sum_040 = sum_040 + idx_040 * step_040;
        }
        else
        {
            sum_040 -= idx_040;
        }
    }
    while (sum_040 > limit_040)
    {
        sum_040 = sum_040 / 2;
    }
    if (sum_040 <= 0 || ratio_040 != 0.0)
    {
        sum_040 = (sum_040 << 1) ^ 0xFF;          // 扩展操作符
        sum_040 += step_040;
    }
    return sum_040;
}

    total = total + compute_040(41, 15);

    /* 每 20 段打一条日志 */
    char *log_040 = "checkpoint 040";


/* ---- 第 041 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_041(int base_041, int limit_041)
{
    int sum_041 = 0;            // 10 进制整型
    int step_041 = 0x29;   // 16 进制整型（值随段落变化）
    double ratio_041 = 2.25;    // 双精度常量
    double sci_041 = 2.500000e-03;      // 带指数的双精度常量
    char *tag_041 = "chunk 041 ok";
    int idx_041;
    for (idx_041 = 0; idx_041 < limit_041; idx_041++)
    {
        if (idx_041 % 2 == 0 && base_041 >= 10)   /* 取模与逻辑与 */
        {
            sum_041 = sum_041 + idx_041 * step_041;
        }
        else
        {
            sum_041 -= idx_041;
        }
    }
    while (sum_041 > limit_041)
    {
        sum_041 = sum_041 / 2;
    }
    if (sum_041 <= 0 || ratio_041 != 0.0)
    {
        sum_041 = (sum_041 << 1) ^ 0xFF;          // 扩展操作符
        sum_041 += step_041;
    }
    return sum_041;
}

    total = total + compute_041(42, 16);


/* ---- 第 042 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_042(int base_042, int limit_042)
{
    int sum_042 = 0;            // 10 进制整型
    int step_042 = 0x2A;   // 16 进制整型（值随段落变化）
    double ratio_042 = 2.75;    // 双精度常量
    double sci_042 = 3.750000e-03;      // 带指数的双精度常量
    char *tag_042 = "chunk 042 ok";
    int idx_042;
    for (idx_042 = 0; idx_042 < limit_042; idx_042++)
    {
        if (idx_042 % 2 == 0 && base_042 >= 10)   /* 取模与逻辑与 */
        {
            sum_042 = sum_042 + idx_042 * step_042;
        }
        else
        {
            sum_042 -= idx_042;
        }
    }
    while (sum_042 > limit_042)
    {
        sum_042 = sum_042 / 2;
    }
    if (sum_042 <= 0 || ratio_042 != 0.0)
    {
        sum_042 = (sum_042 << 1) ^ 0xFF;          // 扩展操作符
        sum_042 += step_042;
    }
    return sum_042;
}

    total = total + compute_042(43, 17);


/* ---- 第 043 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_043(int base_043, int limit_043)
{
    int sum_043 = 0;            // 10 进制整型
    int step_043 = 0x2B;   // 16 进制整型（值随段落变化）
    double ratio_043 = 3.25;    // 双精度常量
    double sci_043 = 5.000000e-03;      // 带指数的双精度常量
    char *tag_043 = "chunk 043 ok";
    int idx_043;
    for (idx_043 = 0; idx_043 < limit_043; idx_043++)
    {
        if (idx_043 % 2 == 0 && base_043 >= 10)   /* 取模与逻辑与 */
        {
            sum_043 = sum_043 + idx_043 * step_043;
        }
        else
        {
            sum_043 -= idx_043;
        }
    }
    while (sum_043 > limit_043)
    {
        sum_043 = sum_043 / 2;
    }
    if (sum_043 <= 0 || ratio_043 != 0.0)
    {
        sum_043 = (sum_043 << 1) ^ 0xFF;          // 扩展操作符
        sum_043 += step_043;
    }
    return sum_043;
}

    total = total + compute_043(44, 18);


/* ---- 第 044 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_044(int base_044, int limit_044)
{
    int sum_044 = 0;            // 10 进制整型
    int step_044 = 0x2C;   // 16 进制整型（值随段落变化）
    double ratio_044 = 3.75;    // 双精度常量
    double sci_044 = 6.250000e-03;      // 带指数的双精度常量
    char *tag_044 = "chunk 044 ok";
    int idx_044;
    for (idx_044 = 0; idx_044 < limit_044; idx_044++)
    {
        if (idx_044 % 2 == 0 && base_044 >= 10)   /* 取模与逻辑与 */
        {
            sum_044 = sum_044 + idx_044 * step_044;
        }
        else
        {
            sum_044 -= idx_044;
        }
    }
    while (sum_044 > limit_044)
    {
        sum_044 = sum_044 / 2;
    }
    if (sum_044 <= 0 || ratio_044 != 0.0)
    {
        sum_044 = (sum_044 << 1) ^ 0xFF;          // 扩展操作符
        sum_044 += step_044;
    }
    return sum_044;
}

    total = total + compute_044(45, 19);


/* ---- 第 045 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_045(int base_045, int limit_045)
{
    int sum_045 = 0;            // 10 进制整型
    int step_045 = 0x2D;   // 16 进制整型（值随段落变化）
    double ratio_045 = 4.25;    // 双精度常量
    double sci_045 = 7.500000e-03;      // 带指数的双精度常量
    char *tag_045 = "chunk 045 ok";
    int idx_045;
    for (idx_045 = 0; idx_045 < limit_045; idx_045++)
    {
        if (idx_045 % 2 == 0 && base_045 >= 10)   /* 取模与逻辑与 */
        {
            sum_045 = sum_045 + idx_045 * step_045;
        }
        else
        {
            sum_045 -= idx_045;
        }
    }
    while (sum_045 > limit_045)
    {
        sum_045 = sum_045 / 2;
    }
    if (sum_045 <= 0 || ratio_045 != 0.0)
    {
        sum_045 = (sum_045 << 1) ^ 0xFF;          // 扩展操作符
        sum_045 += step_045;
    }
    return sum_045;
}

    total = total + compute_045(46, 20);


/* ---- 第 046 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_046(int base_046, int limit_046)
{
    int sum_046 = 0;            // 10 进制整型
    int step_046 = 0x2E;   // 16 进制整型（值随段落变化）
    double ratio_046 = 4.75;    // 双精度常量
    double sci_046 = 8.750000e-03;      // 带指数的双精度常量
    char *tag_046 = "chunk 046 ok";
    int idx_046;
    for (idx_046 = 0; idx_046 < limit_046; idx_046++)
    {
        if (idx_046 % 2 == 0 && base_046 >= 10)   /* 取模与逻辑与 */
        {
            sum_046 = sum_046 + idx_046 * step_046;
        }
        else
        {
            sum_046 -= idx_046;
        }
    }
    while (sum_046 > limit_046)
    {
        sum_046 = sum_046 / 2;
    }
    if (sum_046 <= 0 || ratio_046 != 0.0)
    {
        sum_046 = (sum_046 << 1) ^ 0xFF;          // 扩展操作符
        sum_046 += step_046;
    }
    return sum_046;
}

    total = total + compute_046(47, 21);


/* ---- 第 047 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_047(int base_047, int limit_047)
{
    int sum_047 = 0;            // 10 进制整型
    int step_047 = 0x2F;   // 16 进制整型（值随段落变化）
    double ratio_047 = 5.25;    // 双精度常量
    double sci_047 = 1.000000e-02;      // 带指数的双精度常量
    char *tag_047 = "chunk 047 ok";
    int idx_047;
    for (idx_047 = 0; idx_047 < limit_047; idx_047++)
    {
        if (idx_047 % 2 == 0 && base_047 >= 10)   /* 取模与逻辑与 */
        {
            sum_047 = sum_047 + idx_047 * step_047;
        }
        else
        {
            sum_047 -= idx_047;
        }
    }
    while (sum_047 > limit_047)
    {
        sum_047 = sum_047 / 2;
    }
    if (sum_047 <= 0 || ratio_047 != 0.0)
    {
        sum_047 = (sum_047 << 1) ^ 0xFF;          // 扩展操作符
        sum_047 += step_047;
    }
    return sum_047;
}

    total = total + compute_047(48, 22);


/* ---- 第 048 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_048(int base_048, int limit_048)
{
    int sum_048 = 0;            // 10 进制整型
    int step_048 = 0x30;   // 16 进制整型（值随段落变化）
    double ratio_048 = 5.75;    // 双精度常量
    double sci_048 = 1.250000e-03;      // 带指数的双精度常量
    char *tag_048 = "chunk 048 ok";
    int idx_048;
    for (idx_048 = 0; idx_048 < limit_048; idx_048++)
    {
        if (idx_048 % 2 == 0 && base_048 >= 10)   /* 取模与逻辑与 */
        {
            sum_048 = sum_048 + idx_048 * step_048;
        }
        else
        {
            sum_048 -= idx_048;
        }
    }
    while (sum_048 > limit_048)
    {
        sum_048 = sum_048 / 2;
    }
    if (sum_048 <= 0 || ratio_048 != 0.0)
    {
        sum_048 = (sum_048 << 1) ^ 0xFF;          // 扩展操作符
        sum_048 += step_048;
    }
    return sum_048;
}

    total = total + compute_048(49, 23);


/* ---- 第 049 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_049(int base_049, int limit_049)
{
    int sum_049 = 0;            // 10 进制整型
    int step_049 = 0x31;   // 16 进制整型（值随段落变化）
    double ratio_049 = 6.25;    // 双精度常量
    double sci_049 = 2.500000e-03;      // 带指数的双精度常量
    char *tag_049 = "chunk 049 ok";
    int idx_049;
    for (idx_049 = 0; idx_049 < limit_049; idx_049++)
    {
        if (idx_049 % 2 == 0 && base_049 >= 10)   /* 取模与逻辑与 */
        {
            sum_049 = sum_049 + idx_049 * step_049;
        }
        else
        {
            sum_049 -= idx_049;
        }
    }
    while (sum_049 > limit_049)
    {
        sum_049 = sum_049 / 2;
    }
    if (sum_049 <= 0 || ratio_049 != 0.0)
    {
        sum_049 = (sum_049 << 1) ^ 0xFF;          // 扩展操作符
        sum_049 += step_049;
    }
    return sum_049;
}

    total = total + compute_049(50, 24);


/* ---- 第 050 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_050(int base_050, int limit_050)
{
    int sum_050 = 0;            // 10 进制整型
    int step_050 = 0x32;   // 16 进制整型（值随段落变化）
    double ratio_050 = 6.75;    // 双精度常量
    double sci_050 = 3.750000e-03;      // 带指数的双精度常量
    char *tag_050 = "chunk 050 ok";
    int idx_050;
    for (idx_050 = 0; idx_050 < limit_050; idx_050++)
    {
        if (idx_050 % 2 == 0 && base_050 >= 10)   /* 取模与逻辑与 */
        {
            sum_050 = sum_050 + idx_050 * step_050;
        }
        else
        {
            sum_050 -= idx_050;
        }
    }
    while (sum_050 > limit_050)
    {
        sum_050 = sum_050 / 2;
    }
    if (sum_050 <= 0 || ratio_050 != 0.0)
    {
        sum_050 = (sum_050 << 1) ^ 0xFF;          // 扩展操作符
        sum_050 += step_050;
    }
    return sum_050;
}

    total = total + compute_050(1, 25);


/* ---- 第 051 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_051(int base_051, int limit_051)
{
    int sum_051 = 0;            // 10 进制整型
    int step_051 = 0x33;   // 16 进制整型（值随段落变化）
    double ratio_051 = 7.25;    // 双精度常量
    double sci_051 = 5.000000e-03;      // 带指数的双精度常量
    char *tag_051 = "chunk 051 ok";
    int idx_051;
    for (idx_051 = 0; idx_051 < limit_051; idx_051++)
    {
        if (idx_051 % 2 == 0 && base_051 >= 10)   /* 取模与逻辑与 */
        {
            sum_051 = sum_051 + idx_051 * step_051;
        }
        else
        {
            sum_051 -= idx_051;
        }
    }
    while (sum_051 > limit_051)
    {
        sum_051 = sum_051 / 2;
    }
    if (sum_051 <= 0 || ratio_051 != 0.0)
    {
        sum_051 = (sum_051 << 1) ^ 0xFF;          // 扩展操作符
        sum_051 += step_051;
    }
    return sum_051;
}

    total = total + compute_051(2, 26);


/* ---- 第 052 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_052(int base_052, int limit_052)
{
    int sum_052 = 0;            // 10 进制整型
    int step_052 = 0x34;   // 16 进制整型（值随段落变化）
    double ratio_052 = 7.75;    // 双精度常量
    double sci_052 = 6.250000e-03;      // 带指数的双精度常量
    char *tag_052 = "chunk 052 ok";
    int idx_052;
    for (idx_052 = 0; idx_052 < limit_052; idx_052++)
    {
        if (idx_052 % 2 == 0 && base_052 >= 10)   /* 取模与逻辑与 */
        {
            sum_052 = sum_052 + idx_052 * step_052;
        }
        else
        {
            sum_052 -= idx_052;
        }
    }
    while (sum_052 > limit_052)
    {
        sum_052 = sum_052 / 2;
    }
    if (sum_052 <= 0 || ratio_052 != 0.0)
    {
        sum_052 = (sum_052 << 1) ^ 0xFF;          // 扩展操作符
        sum_052 += step_052;
    }
    return sum_052;
}

    total = total + compute_052(3, 27);


/* ---- 第 053 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_053(int base_053, int limit_053)
{
    int sum_053 = 0;            // 10 进制整型
    int step_053 = 0x35;   // 16 进制整型（值随段落变化）
    double ratio_053 = 8.25;    // 双精度常量
    double sci_053 = 7.500000e-03;      // 带指数的双精度常量
    char *tag_053 = "chunk 053 ok";
    int idx_053;
    for (idx_053 = 0; idx_053 < limit_053; idx_053++)
    {
        if (idx_053 % 2 == 0 && base_053 >= 10)   /* 取模与逻辑与 */
        {
            sum_053 = sum_053 + idx_053 * step_053;
        }
        else
        {
            sum_053 -= idx_053;
        }
    }
    while (sum_053 > limit_053)
    {
        sum_053 = sum_053 / 2;
    }
    if (sum_053 <= 0 || ratio_053 != 0.0)
    {
        sum_053 = (sum_053 << 1) ^ 0xFF;          // 扩展操作符
        sum_053 += step_053;
    }
    return sum_053;
}

    total = total + compute_053(4, 28);


/* ---- 第 054 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_054(int base_054, int limit_054)
{
    int sum_054 = 0;            // 10 进制整型
    int step_054 = 0x36;   // 16 进制整型（值随段落变化）
    double ratio_054 = 8.75;    // 双精度常量
    double sci_054 = 8.750000e-03;      // 带指数的双精度常量
    char *tag_054 = "chunk 054 ok";
    int idx_054;
    for (idx_054 = 0; idx_054 < limit_054; idx_054++)
    {
        if (idx_054 % 2 == 0 && base_054 >= 10)   /* 取模与逻辑与 */
        {
            sum_054 = sum_054 + idx_054 * step_054;
        }
        else
        {
            sum_054 -= idx_054;
        }
    }
    while (sum_054 > limit_054)
    {
        sum_054 = sum_054 / 2;
    }
    if (sum_054 <= 0 || ratio_054 != 0.0)
    {
        sum_054 = (sum_054 << 1) ^ 0xFF;          // 扩展操作符
        sum_054 += step_054;
    }
    return sum_054;
}

    total = total + compute_054(5, 29);


/* ---- 第 055 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_055(int base_055, int limit_055)
{
    int sum_055 = 0;            // 10 进制整型
    int step_055 = 0x37;   // 16 进制整型（值随段落变化）
    double ratio_055 = 9.25;    // 双精度常量
    double sci_055 = 1.000000e-02;      // 带指数的双精度常量
    char *tag_055 = "chunk 055 ok";
    int idx_055;
    for (idx_055 = 0; idx_055 < limit_055; idx_055++)
    {
        if (idx_055 % 2 == 0 && base_055 >= 10)   /* 取模与逻辑与 */
        {
            sum_055 = sum_055 + idx_055 * step_055;
        }
        else
        {
            sum_055 -= idx_055;
        }
    }
    while (sum_055 > limit_055)
    {
        sum_055 = sum_055 / 2;
    }
    if (sum_055 <= 0 || ratio_055 != 0.0)
    {
        sum_055 = (sum_055 << 1) ^ 0xFF;          // 扩展操作符
        sum_055 += step_055;
    }
    return sum_055;
}

    total = total + compute_055(6, 30);


/* ---- 第 056 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_056(int base_056, int limit_056)
{
    int sum_056 = 0;            // 10 进制整型
    int step_056 = 0x38;   // 16 进制整型（值随段落变化）
    double ratio_056 = 9.75;    // 双精度常量
    double sci_056 = 1.250000e-03;      // 带指数的双精度常量
    char *tag_056 = "chunk 056 ok";
    int idx_056;
    for (idx_056 = 0; idx_056 < limit_056; idx_056++)
    {
        if (idx_056 % 2 == 0 && base_056 >= 10)   /* 取模与逻辑与 */
        {
            sum_056 = sum_056 + idx_056 * step_056;
        }
        else
        {
            sum_056 -= idx_056;
        }
    }
    while (sum_056 > limit_056)
    {
        sum_056 = sum_056 / 2;
    }
    if (sum_056 <= 0 || ratio_056 != 0.0)
    {
        sum_056 = (sum_056 << 1) ^ 0xFF;          // 扩展操作符
        sum_056 += step_056;
    }
    return sum_056;
}

    total = total + compute_056(7, 31);


/* ---- 第 057 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_057(int base_057, int limit_057)
{
    int sum_057 = 0;            // 10 进制整型
    int step_057 = 0x39;   // 16 进制整型（值随段落变化）
    double ratio_057 = 10.25;    // 双精度常量
    double sci_057 = 2.500000e-03;      // 带指数的双精度常量
    char *tag_057 = "chunk 057 ok";
    int idx_057;
    for (idx_057 = 0; idx_057 < limit_057; idx_057++)
    {
        if (idx_057 % 2 == 0 && base_057 >= 10)   /* 取模与逻辑与 */
        {
            sum_057 = sum_057 + idx_057 * step_057;
        }
        else
        {
            sum_057 -= idx_057;
        }
    }
    while (sum_057 > limit_057)
    {
        sum_057 = sum_057 / 2;
    }
    if (sum_057 <= 0 || ratio_057 != 0.0)
    {
        sum_057 = (sum_057 << 1) ^ 0xFF;          // 扩展操作符
        sum_057 += step_057;
    }
    return sum_057;
}

    total = total + compute_057(8, 32);


/* ---- 第 058 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_058(int base_058, int limit_058)
{
    int sum_058 = 0;            // 10 进制整型
    int step_058 = 0x3A;   // 16 进制整型（值随段落变化）
    double ratio_058 = 10.75;    // 双精度常量
    double sci_058 = 3.750000e-03;      // 带指数的双精度常量
    char *tag_058 = "chunk 058 ok";
    int idx_058;
    for (idx_058 = 0; idx_058 < limit_058; idx_058++)
    {
        if (idx_058 % 2 == 0 && base_058 >= 10)   /* 取模与逻辑与 */
        {
            sum_058 = sum_058 + idx_058 * step_058;
        }
        else
        {
            sum_058 -= idx_058;
        }
    }
    while (sum_058 > limit_058)
    {
        sum_058 = sum_058 / 2;
    }
    if (sum_058 <= 0 || ratio_058 != 0.0)
    {
        sum_058 = (sum_058 << 1) ^ 0xFF;          // 扩展操作符
        sum_058 += step_058;
    }
    return sum_058;
}

    total = total + compute_058(9, 33);


/* ---- 第 059 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_059(int base_059, int limit_059)
{
    int sum_059 = 0;            // 10 进制整型
    int step_059 = 0x3B;   // 16 进制整型（值随段落变化）
    double ratio_059 = 11.25;    // 双精度常量
    double sci_059 = 5.000000e-03;      // 带指数的双精度常量
    char *tag_059 = "chunk 059 ok";
    int idx_059;
    for (idx_059 = 0; idx_059 < limit_059; idx_059++)
    {
        if (idx_059 % 2 == 0 && base_059 >= 10)   /* 取模与逻辑与 */
        {
            sum_059 = sum_059 + idx_059 * step_059;
        }
        else
        {
            sum_059 -= idx_059;
        }
    }
    while (sum_059 > limit_059)
    {
        sum_059 = sum_059 / 2;
    }
    if (sum_059 <= 0 || ratio_059 != 0.0)
    {
        sum_059 = (sum_059 << 1) ^ 0xFF;          // 扩展操作符
        sum_059 += step_059;
    }
    return sum_059;
}

    total = total + compute_059(10, 34);


/* ---- 第 060 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_060(int base_060, int limit_060)
{
    int sum_060 = 0;            // 10 进制整型
    int step_060 = 0x3C;   // 16 进制整型（值随段落变化）
    double ratio_060 = 11.75;    // 双精度常量
    double sci_060 = 6.250000e-03;      // 带指数的双精度常量
    char *tag_060 = "chunk 060 ok";
    int idx_060;
    for (idx_060 = 0; idx_060 < limit_060; idx_060++)
    {
        if (idx_060 % 2 == 0 && base_060 >= 10)   /* 取模与逻辑与 */
        {
            sum_060 = sum_060 + idx_060 * step_060;
        }
        else
        {
            sum_060 -= idx_060;
        }
    }
    while (sum_060 > limit_060)
    {
        sum_060 = sum_060 / 2;
    }
    if (sum_060 <= 0 || ratio_060 != 0.0)
    {
        sum_060 = (sum_060 << 1) ^ 0xFF;          // 扩展操作符
        sum_060 += step_060;
    }
    return sum_060;
}

    total = total + compute_060(11, 5);

    /* 每 20 段打一条日志 */
    char *log_060 = "checkpoint 060";


/* ---- 第 061 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_061(int base_061, int limit_061)
{
    int sum_061 = 0;            // 10 进制整型
    int step_061 = 0x3D;   // 16 进制整型（值随段落变化）
    double ratio_061 = 12.25;    // 双精度常量
    double sci_061 = 7.500000e-03;      // 带指数的双精度常量
    char *tag_061 = "chunk 061 ok";
    int idx_061;
    for (idx_061 = 0; idx_061 < limit_061; idx_061++)
    {
        if (idx_061 % 2 == 0 && base_061 >= 10)   /* 取模与逻辑与 */
        {
            sum_061 = sum_061 + idx_061 * step_061;
        }
        else
        {
            sum_061 -= idx_061;
        }
    }
    while (sum_061 > limit_061)
    {
        sum_061 = sum_061 / 2;
    }
    if (sum_061 <= 0 || ratio_061 != 0.0)
    {
        sum_061 = (sum_061 << 1) ^ 0xFF;          // 扩展操作符
        sum_061 += step_061;
    }
    return sum_061;
}

    total = total + compute_061(12, 6);


/* ---- 第 062 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_062(int base_062, int limit_062)
{
    int sum_062 = 0;            // 10 进制整型
    int step_062 = 0x3E;   // 16 进制整型（值随段落变化）
    double ratio_062 = 12.75;    // 双精度常量
    double sci_062 = 8.750000e-03;      // 带指数的双精度常量
    char *tag_062 = "chunk 062 ok";
    int idx_062;
    for (idx_062 = 0; idx_062 < limit_062; idx_062++)
    {
        if (idx_062 % 2 == 0 && base_062 >= 10)   /* 取模与逻辑与 */
        {
            sum_062 = sum_062 + idx_062 * step_062;
        }
        else
        {
            sum_062 -= idx_062;
        }
    }
    while (sum_062 > limit_062)
    {
        sum_062 = sum_062 / 2;
    }
    if (sum_062 <= 0 || ratio_062 != 0.0)
    {
        sum_062 = (sum_062 << 1) ^ 0xFF;          // 扩展操作符
        sum_062 += step_062;
    }
    return sum_062;
}

    total = total + compute_062(13, 7);


/* ---- 第 063 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_063(int base_063, int limit_063)
{
    int sum_063 = 0;            // 10 进制整型
    int step_063 = 0x3F;   // 16 进制整型（值随段落变化）
    double ratio_063 = 13.25;    // 双精度常量
    double sci_063 = 1.000000e-02;      // 带指数的双精度常量
    char *tag_063 = "chunk 063 ok";
    int idx_063;
    for (idx_063 = 0; idx_063 < limit_063; idx_063++)
    {
        if (idx_063 % 2 == 0 && base_063 >= 10)   /* 取模与逻辑与 */
        {
            sum_063 = sum_063 + idx_063 * step_063;
        }
        else
        {
            sum_063 -= idx_063;
        }
    }
    while (sum_063 > limit_063)
    {
        sum_063 = sum_063 / 2;
    }
    if (sum_063 <= 0 || ratio_063 != 0.0)
    {
        sum_063 = (sum_063 << 1) ^ 0xFF;          // 扩展操作符
        sum_063 += step_063;
    }
    return sum_063;
}

    total = total + compute_063(14, 8);


/* ---- 第 064 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_064(int base_064, int limit_064)
{
    int sum_064 = 0;            // 10 进制整型
    int step_064 = 0x40;   // 16 进制整型（值随段落变化）
    double ratio_064 = 13.75;    // 双精度常量
    double sci_064 = 1.250000e-03;      // 带指数的双精度常量
    char *tag_064 = "chunk 064 ok";
    int idx_064;
    for (idx_064 = 0; idx_064 < limit_064; idx_064++)
    {
        if (idx_064 % 2 == 0 && base_064 >= 10)   /* 取模与逻辑与 */
        {
            sum_064 = sum_064 + idx_064 * step_064;
        }
        else
        {
            sum_064 -= idx_064;
        }
    }
    while (sum_064 > limit_064)
    {
        sum_064 = sum_064 / 2;
    }
    if (sum_064 <= 0 || ratio_064 != 0.0)
    {
        sum_064 = (sum_064 << 1) ^ 0xFF;          // 扩展操作符
        sum_064 += step_064;
    }
    return sum_064;
}

    total = total + compute_064(15, 9);


/* ---- 第 065 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_065(int base_065, int limit_065)
{
    int sum_065 = 0;            // 10 进制整型
    int step_065 = 0x41;   // 16 进制整型（值随段落变化）
    double ratio_065 = 14.25;    // 双精度常量
    double sci_065 = 2.500000e-03;      // 带指数的双精度常量
    char *tag_065 = "chunk 065 ok";
    int idx_065;
    for (idx_065 = 0; idx_065 < limit_065; idx_065++)
    {
        if (idx_065 % 2 == 0 && base_065 >= 10)   /* 取模与逻辑与 */
        {
            sum_065 = sum_065 + idx_065 * step_065;
        }
        else
        {
            sum_065 -= idx_065;
        }
    }
    while (sum_065 > limit_065)
    {
        sum_065 = sum_065 / 2;
    }
    if (sum_065 <= 0 || ratio_065 != 0.0)
    {
        sum_065 = (sum_065 << 1) ^ 0xFF;          // 扩展操作符
        sum_065 += step_065;
    }
    return sum_065;
}

    total = total + compute_065(16, 10);


/* ---- 第 066 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_066(int base_066, int limit_066)
{
    int sum_066 = 0;            // 10 进制整型
    int step_066 = 0x42;   // 16 进制整型（值随段落变化）
    double ratio_066 = 14.75;    // 双精度常量
    double sci_066 = 3.750000e-03;      // 带指数的双精度常量
    char *tag_066 = "chunk 066 ok";
    int idx_066;
    for (idx_066 = 0; idx_066 < limit_066; idx_066++)
    {
        if (idx_066 % 2 == 0 && base_066 >= 10)   /* 取模与逻辑与 */
        {
            sum_066 = sum_066 + idx_066 * step_066;
        }
        else
        {
            sum_066 -= idx_066;
        }
    }
    while (sum_066 > limit_066)
    {
        sum_066 = sum_066 / 2;
    }
    if (sum_066 <= 0 || ratio_066 != 0.0)
    {
        sum_066 = (sum_066 << 1) ^ 0xFF;          // 扩展操作符
        sum_066 += step_066;
    }
    return sum_066;
}

    total = total + compute_066(17, 11);


/* ---- 第 067 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_067(int base_067, int limit_067)
{
    int sum_067 = 0;            // 10 进制整型
    int step_067 = 0x43;   // 16 进制整型（值随段落变化）
    double ratio_067 = 15.25;    // 双精度常量
    double sci_067 = 5.000000e-03;      // 带指数的双精度常量
    char *tag_067 = "chunk 067 ok";
    int idx_067;
    for (idx_067 = 0; idx_067 < limit_067; idx_067++)
    {
        if (idx_067 % 2 == 0 && base_067 >= 10)   /* 取模与逻辑与 */
        {
            sum_067 = sum_067 + idx_067 * step_067;
        }
        else
        {
            sum_067 -= idx_067;
        }
    }
    while (sum_067 > limit_067)
    {
        sum_067 = sum_067 / 2;
    }
    if (sum_067 <= 0 || ratio_067 != 0.0)
    {
        sum_067 = (sum_067 << 1) ^ 0xFF;          // 扩展操作符
        sum_067 += step_067;
    }
    return sum_067;
}

    total = total + compute_067(18, 12);


/* ---- 第 068 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_068(int base_068, int limit_068)
{
    int sum_068 = 0;            // 10 进制整型
    int step_068 = 0x44;   // 16 进制整型（值随段落变化）
    double ratio_068 = 15.75;    // 双精度常量
    double sci_068 = 6.250000e-03;      // 带指数的双精度常量
    char *tag_068 = "chunk 068 ok";
    int idx_068;
    for (idx_068 = 0; idx_068 < limit_068; idx_068++)
    {
        if (idx_068 % 2 == 0 && base_068 >= 10)   /* 取模与逻辑与 */
        {
            sum_068 = sum_068 + idx_068 * step_068;
        }
        else
        {
            sum_068 -= idx_068;
        }
    }
    while (sum_068 > limit_068)
    {
        sum_068 = sum_068 / 2;
    }
    if (sum_068 <= 0 || ratio_068 != 0.0)
    {
        sum_068 = (sum_068 << 1) ^ 0xFF;          // 扩展操作符
        sum_068 += step_068;
    }
    return sum_068;
}

    total = total + compute_068(19, 13);


/* ---- 第 069 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_069(int base_069, int limit_069)
{
    int sum_069 = 0;            // 10 进制整型
    int step_069 = 0x45;   // 16 进制整型（值随段落变化）
    double ratio_069 = 16.25;    // 双精度常量
    double sci_069 = 7.500000e-03;      // 带指数的双精度常量
    char *tag_069 = "chunk 069 ok";
    int idx_069;
    for (idx_069 = 0; idx_069 < limit_069; idx_069++)
    {
        if (idx_069 % 2 == 0 && base_069 >= 10)   /* 取模与逻辑与 */
        {
            sum_069 = sum_069 + idx_069 * step_069;
        }
        else
        {
            sum_069 -= idx_069;
        }
    }
    while (sum_069 > limit_069)
    {
        sum_069 = sum_069 / 2;
    }
    if (sum_069 <= 0 || ratio_069 != 0.0)
    {
        sum_069 = (sum_069 << 1) ^ 0xFF;          // 扩展操作符
        sum_069 += step_069;
    }
    return sum_069;
}

    total = total + compute_069(20, 14);


/* ---- 第 070 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_070(int base_070, int limit_070)
{
    int sum_070 = 0;            // 10 进制整型
    int step_070 = 0x46;   // 16 进制整型（值随段落变化）
    double ratio_070 = 16.75;    // 双精度常量
    double sci_070 = 8.750000e-03;      // 带指数的双精度常量
    char *tag_070 = "chunk 070 ok";
    int idx_070;
    for (idx_070 = 0; idx_070 < limit_070; idx_070++)
    {
        if (idx_070 % 2 == 0 && base_070 >= 10)   /* 取模与逻辑与 */
        {
            sum_070 = sum_070 + idx_070 * step_070;
        }
        else
        {
            sum_070 -= idx_070;
        }
    }
    while (sum_070 > limit_070)
    {
        sum_070 = sum_070 / 2;
    }
    if (sum_070 <= 0 || ratio_070 != 0.0)
    {
        sum_070 = (sum_070 << 1) ^ 0xFF;          // 扩展操作符
        sum_070 += step_070;
    }
    return sum_070;
}

    total = total + compute_070(21, 15);


/* ---- 第 071 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_071(int base_071, int limit_071)
{
    int sum_071 = 0;            // 10 进制整型
    int step_071 = 0x47;   // 16 进制整型（值随段落变化）
    double ratio_071 = 17.25;    // 双精度常量
    double sci_071 = 1.000000e-02;      // 带指数的双精度常量
    char *tag_071 = "chunk 071 ok";
    int idx_071;
    for (idx_071 = 0; idx_071 < limit_071; idx_071++)
    {
        if (idx_071 % 2 == 0 && base_071 >= 10)   /* 取模与逻辑与 */
        {
            sum_071 = sum_071 + idx_071 * step_071;
        }
        else
        {
            sum_071 -= idx_071;
        }
    }
    while (sum_071 > limit_071)
    {
        sum_071 = sum_071 / 2;
    }
    if (sum_071 <= 0 || ratio_071 != 0.0)
    {
        sum_071 = (sum_071 << 1) ^ 0xFF;          // 扩展操作符
        sum_071 += step_071;
    }
    return sum_071;
}

    total = total + compute_071(22, 16);


/* ---- 第 072 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_072(int base_072, int limit_072)
{
    int sum_072 = 0;            // 10 进制整型
    int step_072 = 0x48;   // 16 进制整型（值随段落变化）
    double ratio_072 = 17.75;    // 双精度常量
    double sci_072 = 1.250000e-03;      // 带指数的双精度常量
    char *tag_072 = "chunk 072 ok";
    int idx_072;
    for (idx_072 = 0; idx_072 < limit_072; idx_072++)
    {
        if (idx_072 % 2 == 0 && base_072 >= 10)   /* 取模与逻辑与 */
        {
            sum_072 = sum_072 + idx_072 * step_072;
        }
        else
        {
            sum_072 -= idx_072;
        }
    }
    while (sum_072 > limit_072)
    {
        sum_072 = sum_072 / 2;
    }
    if (sum_072 <= 0 || ratio_072 != 0.0)
    {
        sum_072 = (sum_072 << 1) ^ 0xFF;          // 扩展操作符
        sum_072 += step_072;
    }
    return sum_072;
}

    total = total + compute_072(23, 17);


/* ---- 第 073 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_073(int base_073, int limit_073)
{
    int sum_073 = 0;            // 10 进制整型
    int step_073 = 0x49;   // 16 进制整型（值随段落变化）
    double ratio_073 = 18.25;    // 双精度常量
    double sci_073 = 2.500000e-03;      // 带指数的双精度常量
    char *tag_073 = "chunk 073 ok";
    int idx_073;
    for (idx_073 = 0; idx_073 < limit_073; idx_073++)
    {
        if (idx_073 % 2 == 0 && base_073 >= 10)   /* 取模与逻辑与 */
        {
            sum_073 = sum_073 + idx_073 * step_073;
        }
        else
        {
            sum_073 -= idx_073;
        }
    }
    while (sum_073 > limit_073)
    {
        sum_073 = sum_073 / 2;
    }
    if (sum_073 <= 0 || ratio_073 != 0.0)
    {
        sum_073 = (sum_073 << 1) ^ 0xFF;          // 扩展操作符
        sum_073 += step_073;
    }
    return sum_073;
}

    total = total + compute_073(24, 18);


/* ---- 第 074 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_074(int base_074, int limit_074)
{
    int sum_074 = 0;            // 10 进制整型
    int step_074 = 0x4A;   // 16 进制整型（值随段落变化）
    double ratio_074 = 0.25;    // 双精度常量
    double sci_074 = 3.750000e-03;      // 带指数的双精度常量
    char *tag_074 = "chunk 074 ok";
    int idx_074;
    for (idx_074 = 0; idx_074 < limit_074; idx_074++)
    {
        if (idx_074 % 2 == 0 && base_074 >= 10)   /* 取模与逻辑与 */
        {
            sum_074 = sum_074 + idx_074 * step_074;
        }
        else
        {
            sum_074 -= idx_074;
        }
    }
    while (sum_074 > limit_074)
    {
        sum_074 = sum_074 / 2;
    }
    if (sum_074 <= 0 || ratio_074 != 0.0)
    {
        sum_074 = (sum_074 << 1) ^ 0xFF;          // 扩展操作符
        sum_074 += step_074;
    }
    return sum_074;
}

    total = total + compute_074(25, 19);


/* ---- 第 075 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_075(int base_075, int limit_075)
{
    int sum_075 = 0;            // 10 进制整型
    int step_075 = 0x4B;   // 16 进制整型（值随段落变化）
    double ratio_075 = 0.75;    // 双精度常量
    double sci_075 = 5.000000e-03;      // 带指数的双精度常量
    char *tag_075 = "chunk 075 ok";
    int idx_075;
    for (idx_075 = 0; idx_075 < limit_075; idx_075++)
    {
        if (idx_075 % 2 == 0 && base_075 >= 10)   /* 取模与逻辑与 */
        {
            sum_075 = sum_075 + idx_075 * step_075;
        }
        else
        {
            sum_075 -= idx_075;
        }
    }
    while (sum_075 > limit_075)
    {
        sum_075 = sum_075 / 2;
    }
    if (sum_075 <= 0 || ratio_075 != 0.0)
    {
        sum_075 = (sum_075 << 1) ^ 0xFF;          // 扩展操作符
        sum_075 += step_075;
    }
    return sum_075;
}

    total = total + compute_075(26, 20);


/* ---- 第 076 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_076(int base_076, int limit_076)
{
    int sum_076 = 0;            // 10 进制整型
    int step_076 = 0x4C;   // 16 进制整型（值随段落变化）
    double ratio_076 = 1.25;    // 双精度常量
    double sci_076 = 6.250000e-03;      // 带指数的双精度常量
    char *tag_076 = "chunk 076 ok";
    int idx_076;
    for (idx_076 = 0; idx_076 < limit_076; idx_076++)
    {
        if (idx_076 % 2 == 0 && base_076 >= 10)   /* 取模与逻辑与 */
        {
            sum_076 = sum_076 + idx_076 * step_076;
        }
        else
        {
            sum_076 -= idx_076;
        }
    }
    while (sum_076 > limit_076)
    {
        sum_076 = sum_076 / 2;
    }
    if (sum_076 <= 0 || ratio_076 != 0.0)
    {
        sum_076 = (sum_076 << 1) ^ 0xFF;          // 扩展操作符
        sum_076 += step_076;
    }
    return sum_076;
}

    total = total + compute_076(27, 21);


/* ---- 第 077 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_077(int base_077, int limit_077)
{
    int sum_077 = 0;            // 10 进制整型
    int step_077 = 0x4D;   // 16 进制整型（值随段落变化）
    double ratio_077 = 1.75;    // 双精度常量
    double sci_077 = 7.500000e-03;      // 带指数的双精度常量
    char *tag_077 = "chunk 077 ok";
    int idx_077;
    for (idx_077 = 0; idx_077 < limit_077; idx_077++)
    {
        if (idx_077 % 2 == 0 && base_077 >= 10)   /* 取模与逻辑与 */
        {
            sum_077 = sum_077 + idx_077 * step_077;
        }
        else
        {
            sum_077 -= idx_077;
        }
    }
    while (sum_077 > limit_077)
    {
        sum_077 = sum_077 / 2;
    }
    if (sum_077 <= 0 || ratio_077 != 0.0)
    {
        sum_077 = (sum_077 << 1) ^ 0xFF;          // 扩展操作符
        sum_077 += step_077;
    }
    return sum_077;
}

    total = total + compute_077(28, 22);


/* ---- 第 078 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_078(int base_078, int limit_078)
{
    int sum_078 = 0;            // 10 进制整型
    int step_078 = 0x4E;   // 16 进制整型（值随段落变化）
    double ratio_078 = 2.25;    // 双精度常量
    double sci_078 = 8.750000e-03;      // 带指数的双精度常量
    char *tag_078 = "chunk 078 ok";
    int idx_078;
    for (idx_078 = 0; idx_078 < limit_078; idx_078++)
    {
        if (idx_078 % 2 == 0 && base_078 >= 10)   /* 取模与逻辑与 */
        {
            sum_078 = sum_078 + idx_078 * step_078;
        }
        else
        {
            sum_078 -= idx_078;
        }
    }
    while (sum_078 > limit_078)
    {
        sum_078 = sum_078 / 2;
    }
    if (sum_078 <= 0 || ratio_078 != 0.0)
    {
        sum_078 = (sum_078 << 1) ^ 0xFF;          // 扩展操作符
        sum_078 += step_078;
    }
    return sum_078;
}

    total = total + compute_078(29, 23);


/* ---- 第 079 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_079(int base_079, int limit_079)
{
    int sum_079 = 0;            // 10 进制整型
    int step_079 = 0x4F;   // 16 进制整型（值随段落变化）
    double ratio_079 = 2.75;    // 双精度常量
    double sci_079 = 1.000000e-02;      // 带指数的双精度常量
    char *tag_079 = "chunk 079 ok";
    int idx_079;
    for (idx_079 = 0; idx_079 < limit_079; idx_079++)
    {
        if (idx_079 % 2 == 0 && base_079 >= 10)   /* 取模与逻辑与 */
        {
            sum_079 = sum_079 + idx_079 * step_079;
        }
        else
        {
            sum_079 -= idx_079;
        }
    }
    while (sum_079 > limit_079)
    {
        sum_079 = sum_079 / 2;
    }
    if (sum_079 <= 0 || ratio_079 != 0.0)
    {
        sum_079 = (sum_079 << 1) ^ 0xFF;          // 扩展操作符
        sum_079 += step_079;
    }
    return sum_079;
}

    total = total + compute_079(30, 24);


/* ---- 第 080 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_080(int base_080, int limit_080)
{
    int sum_080 = 0;            // 10 进制整型
    int step_080 = 0x50;   // 16 进制整型（值随段落变化）
    double ratio_080 = 3.25;    // 双精度常量
    double sci_080 = 1.250000e-03;      // 带指数的双精度常量
    char *tag_080 = "chunk 080 ok";
    int idx_080;
    for (idx_080 = 0; idx_080 < limit_080; idx_080++)
    {
        if (idx_080 % 2 == 0 && base_080 >= 10)   /* 取模与逻辑与 */
        {
            sum_080 = sum_080 + idx_080 * step_080;
        }
        else
        {
            sum_080 -= idx_080;
        }
    }
    while (sum_080 > limit_080)
    {
        sum_080 = sum_080 / 2;
    }
    if (sum_080 <= 0 || ratio_080 != 0.0)
    {
        sum_080 = (sum_080 << 1) ^ 0xFF;          // 扩展操作符
        sum_080 += step_080;
    }
    return sum_080;
}

    total = total + compute_080(31, 25);

    /* 每 20 段打一条日志 */
    char *log_080 = "checkpoint 080";


/* ---- 第 081 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_081(int base_081, int limit_081)
{
    int sum_081 = 0;            // 10 进制整型
    int step_081 = 0x51;   // 16 进制整型（值随段落变化）
    double ratio_081 = 3.75;    // 双精度常量
    double sci_081 = 2.500000e-03;      // 带指数的双精度常量
    char *tag_081 = "chunk 081 ok";
    int idx_081;
    for (idx_081 = 0; idx_081 < limit_081; idx_081++)
    {
        if (idx_081 % 2 == 0 && base_081 >= 10)   /* 取模与逻辑与 */
        {
            sum_081 = sum_081 + idx_081 * step_081;
        }
        else
        {
            sum_081 -= idx_081;
        }
    }
    while (sum_081 > limit_081)
    {
        sum_081 = sum_081 / 2;
    }
    if (sum_081 <= 0 || ratio_081 != 0.0)
    {
        sum_081 = (sum_081 << 1) ^ 0xFF;          // 扩展操作符
        sum_081 += step_081;
    }
    return sum_081;
}

    total = total + compute_081(32, 26);


/* ---- 第 082 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_082(int base_082, int limit_082)
{
    int sum_082 = 0;            // 10 进制整型
    int step_082 = 0x52;   // 16 进制整型（值随段落变化）
    double ratio_082 = 4.25;    // 双精度常量
    double sci_082 = 3.750000e-03;      // 带指数的双精度常量
    char *tag_082 = "chunk 082 ok";
    int idx_082;
    for (idx_082 = 0; idx_082 < limit_082; idx_082++)
    {
        if (idx_082 % 2 == 0 && base_082 >= 10)   /* 取模与逻辑与 */
        {
            sum_082 = sum_082 + idx_082 * step_082;
        }
        else
        {
            sum_082 -= idx_082;
        }
    }
    while (sum_082 > limit_082)
    {
        sum_082 = sum_082 / 2;
    }
    if (sum_082 <= 0 || ratio_082 != 0.0)
    {
        sum_082 = (sum_082 << 1) ^ 0xFF;          // 扩展操作符
        sum_082 += step_082;
    }
    return sum_082;
}

    total = total + compute_082(33, 27);


/* ---- 第 083 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_083(int base_083, int limit_083)
{
    int sum_083 = 0;            // 10 进制整型
    int step_083 = 0x53;   // 16 进制整型（值随段落变化）
    double ratio_083 = 4.75;    // 双精度常量
    double sci_083 = 5.000000e-03;      // 带指数的双精度常量
    char *tag_083 = "chunk 083 ok";
    int idx_083;
    for (idx_083 = 0; idx_083 < limit_083; idx_083++)
    {
        if (idx_083 % 2 == 0 && base_083 >= 10)   /* 取模与逻辑与 */
        {
            sum_083 = sum_083 + idx_083 * step_083;
        }
        else
        {
            sum_083 -= idx_083;
        }
    }
    while (sum_083 > limit_083)
    {
        sum_083 = sum_083 / 2;
    }
    if (sum_083 <= 0 || ratio_083 != 0.0)
    {
        sum_083 = (sum_083 << 1) ^ 0xFF;          // 扩展操作符
        sum_083 += step_083;
    }
    return sum_083;
}

    total = total + compute_083(34, 28);


/* ---- 第 084 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_084(int base_084, int limit_084)
{
    int sum_084 = 0;            // 10 进制整型
    int step_084 = 0x54;   // 16 进制整型（值随段落变化）
    double ratio_084 = 5.25;    // 双精度常量
    double sci_084 = 6.250000e-03;      // 带指数的双精度常量
    char *tag_084 = "chunk 084 ok";
    int idx_084;
    for (idx_084 = 0; idx_084 < limit_084; idx_084++)
    {
        if (idx_084 % 2 == 0 && base_084 >= 10)   /* 取模与逻辑与 */
        {
            sum_084 = sum_084 + idx_084 * step_084;
        }
        else
        {
            sum_084 -= idx_084;
        }
    }
    while (sum_084 > limit_084)
    {
        sum_084 = sum_084 / 2;
    }
    if (sum_084 <= 0 || ratio_084 != 0.0)
    {
        sum_084 = (sum_084 << 1) ^ 0xFF;          // 扩展操作符
        sum_084 += step_084;
    }
    return sum_084;
}

    total = total + compute_084(35, 29);


/* ---- 第 085 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_085(int base_085, int limit_085)
{
    int sum_085 = 0;            // 10 进制整型
    int step_085 = 0x55;   // 16 进制整型（值随段落变化）
    double ratio_085 = 5.75;    // 双精度常量
    double sci_085 = 7.500000e-03;      // 带指数的双精度常量
    char *tag_085 = "chunk 085 ok";
    int idx_085;
    for (idx_085 = 0; idx_085 < limit_085; idx_085++)
    {
        if (idx_085 % 2 == 0 && base_085 >= 10)   /* 取模与逻辑与 */
        {
            sum_085 = sum_085 + idx_085 * step_085;
        }
        else
        {
            sum_085 -= idx_085;
        }
    }
    while (sum_085 > limit_085)
    {
        sum_085 = sum_085 / 2;
    }
    if (sum_085 <= 0 || ratio_085 != 0.0)
    {
        sum_085 = (sum_085 << 1) ^ 0xFF;          // 扩展操作符
        sum_085 += step_085;
    }
    return sum_085;
}

    total = total + compute_085(36, 30);


/* ---- 第 086 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_086(int base_086, int limit_086)
{
    int sum_086 = 0;            // 10 进制整型
    int step_086 = 0x56;   // 16 进制整型（值随段落变化）
    double ratio_086 = 6.25;    // 双精度常量
    double sci_086 = 8.750000e-03;      // 带指数的双精度常量
    char *tag_086 = "chunk 086 ok";
    int idx_086;
    for (idx_086 = 0; idx_086 < limit_086; idx_086++)
    {
        if (idx_086 % 2 == 0 && base_086 >= 10)   /* 取模与逻辑与 */
        {
            sum_086 = sum_086 + idx_086 * step_086;
        }
        else
        {
            sum_086 -= idx_086;
        }
    }
    while (sum_086 > limit_086)
    {
        sum_086 = sum_086 / 2;
    }
    if (sum_086 <= 0 || ratio_086 != 0.0)
    {
        sum_086 = (sum_086 << 1) ^ 0xFF;          // 扩展操作符
        sum_086 += step_086;
    }
    return sum_086;
}

    total = total + compute_086(37, 31);


/* ---- 第 087 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_087(int base_087, int limit_087)
{
    int sum_087 = 0;            // 10 进制整型
    int step_087 = 0x57;   // 16 进制整型（值随段落变化）
    double ratio_087 = 6.75;    // 双精度常量
    double sci_087 = 1.000000e-02;      // 带指数的双精度常量
    char *tag_087 = "chunk 087 ok";
    int idx_087;
    for (idx_087 = 0; idx_087 < limit_087; idx_087++)
    {
        if (idx_087 % 2 == 0 && base_087 >= 10)   /* 取模与逻辑与 */
        {
            sum_087 = sum_087 + idx_087 * step_087;
        }
        else
        {
            sum_087 -= idx_087;
        }
    }
    while (sum_087 > limit_087)
    {
        sum_087 = sum_087 / 2;
    }
    if (sum_087 <= 0 || ratio_087 != 0.0)
    {
        sum_087 = (sum_087 << 1) ^ 0xFF;          // 扩展操作符
        sum_087 += step_087;
    }
    return sum_087;
}

    total = total + compute_087(38, 32);


/* ---- 第 088 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_088(int base_088, int limit_088)
{
    int sum_088 = 0;            // 10 进制整型
    int step_088 = 0x58;   // 16 进制整型（值随段落变化）
    double ratio_088 = 7.25;    // 双精度常量
    double sci_088 = 1.250000e-03;      // 带指数的双精度常量
    char *tag_088 = "chunk 088 ok";
    int idx_088;
    for (idx_088 = 0; idx_088 < limit_088; idx_088++)
    {
        if (idx_088 % 2 == 0 && base_088 >= 10)   /* 取模与逻辑与 */
        {
            sum_088 = sum_088 + idx_088 * step_088;
        }
        else
        {
            sum_088 -= idx_088;
        }
    }
    while (sum_088 > limit_088)
    {
        sum_088 = sum_088 / 2;
    }
    if (sum_088 <= 0 || ratio_088 != 0.0)
    {
        sum_088 = (sum_088 << 1) ^ 0xFF;          // 扩展操作符
        sum_088 += step_088;
    }
    return sum_088;
}

    total = total + compute_088(39, 33);


/* ---- 第 089 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_089(int base_089, int limit_089)
{
    int sum_089 = 0;            // 10 进制整型
    int step_089 = 0x59;   // 16 进制整型（值随段落变化）
    double ratio_089 = 7.75;    // 双精度常量
    double sci_089 = 2.500000e-03;      // 带指数的双精度常量
    char *tag_089 = "chunk 089 ok";
    int idx_089;
    for (idx_089 = 0; idx_089 < limit_089; idx_089++)
    {
        if (idx_089 % 2 == 0 && base_089 >= 10)   /* 取模与逻辑与 */
        {
            sum_089 = sum_089 + idx_089 * step_089;
        }
        else
        {
            sum_089 -= idx_089;
        }
    }
    while (sum_089 > limit_089)
    {
        sum_089 = sum_089 / 2;
    }
    if (sum_089 <= 0 || ratio_089 != 0.0)
    {
        sum_089 = (sum_089 << 1) ^ 0xFF;          // 扩展操作符
        sum_089 += step_089;
    }
    return sum_089;
}

    total = total + compute_089(40, 34);


/* ---- 第 090 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_090(int base_090, int limit_090)
{
    int sum_090 = 0;            // 10 进制整型
    int step_090 = 0x5A;   // 16 进制整型（值随段落变化）
    double ratio_090 = 8.25;    // 双精度常量
    double sci_090 = 3.750000e-03;      // 带指数的双精度常量
    char *tag_090 = "chunk 090 ok";
    int idx_090;
    for (idx_090 = 0; idx_090 < limit_090; idx_090++)
    {
        if (idx_090 % 2 == 0 && base_090 >= 10)   /* 取模与逻辑与 */
        {
            sum_090 = sum_090 + idx_090 * step_090;
        }
        else
        {
            sum_090 -= idx_090;
        }
    }
    while (sum_090 > limit_090)
    {
        sum_090 = sum_090 / 2;
    }
    if (sum_090 <= 0 || ratio_090 != 0.0)
    {
        sum_090 = (sum_090 << 1) ^ 0xFF;          // 扩展操作符
        sum_090 += step_090;
    }
    return sum_090;
}

    total = total + compute_090(41, 5);


/* ---- 第 091 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_091(int base_091, int limit_091)
{
    int sum_091 = 0;            // 10 进制整型
    int step_091 = 0x5B;   // 16 进制整型（值随段落变化）
    double ratio_091 = 8.75;    // 双精度常量
    double sci_091 = 5.000000e-03;      // 带指数的双精度常量
    char *tag_091 = "chunk 091 ok";
    int idx_091;
    for (idx_091 = 0; idx_091 < limit_091; idx_091++)
    {
        if (idx_091 % 2 == 0 && base_091 >= 10)   /* 取模与逻辑与 */
        {
            sum_091 = sum_091 + idx_091 * step_091;
        }
        else
        {
            sum_091 -= idx_091;
        }
    }
    while (sum_091 > limit_091)
    {
        sum_091 = sum_091 / 2;
    }
    if (sum_091 <= 0 || ratio_091 != 0.0)
    {
        sum_091 = (sum_091 << 1) ^ 0xFF;          // 扩展操作符
        sum_091 += step_091;
    }
    return sum_091;
}

    total = total + compute_091(42, 6);


/* ---- 第 092 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_092(int base_092, int limit_092)
{
    int sum_092 = 0;            // 10 进制整型
    int step_092 = 0x5C;   // 16 进制整型（值随段落变化）
    double ratio_092 = 9.25;    // 双精度常量
    double sci_092 = 6.250000e-03;      // 带指数的双精度常量
    char *tag_092 = "chunk 092 ok";
    int idx_092;
    for (idx_092 = 0; idx_092 < limit_092; idx_092++)
    {
        if (idx_092 % 2 == 0 && base_092 >= 10)   /* 取模与逻辑与 */
        {
            sum_092 = sum_092 + idx_092 * step_092;
        }
        else
        {
            sum_092 -= idx_092;
        }
    }
    while (sum_092 > limit_092)
    {
        sum_092 = sum_092 / 2;
    }
    if (sum_092 <= 0 || ratio_092 != 0.0)
    {
        sum_092 = (sum_092 << 1) ^ 0xFF;          // 扩展操作符
        sum_092 += step_092;
    }
    return sum_092;
}

    total = total + compute_092(43, 7);


/* ---- 第 093 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_093(int base_093, int limit_093)
{
    int sum_093 = 0;            // 10 进制整型
    int step_093 = 0x5D;   // 16 进制整型（值随段落变化）
    double ratio_093 = 9.75;    // 双精度常量
    double sci_093 = 7.500000e-03;      // 带指数的双精度常量
    char *tag_093 = "chunk 093 ok";
    int idx_093;
    for (idx_093 = 0; idx_093 < limit_093; idx_093++)
    {
        if (idx_093 % 2 == 0 && base_093 >= 10)   /* 取模与逻辑与 */
        {
            sum_093 = sum_093 + idx_093 * step_093;
        }
        else
        {
            sum_093 -= idx_093;
        }
    }
    while (sum_093 > limit_093)
    {
        sum_093 = sum_093 / 2;
    }
    if (sum_093 <= 0 || ratio_093 != 0.0)
    {
        sum_093 = (sum_093 << 1) ^ 0xFF;          // 扩展操作符
        sum_093 += step_093;
    }
    return sum_093;
}

    total = total + compute_093(44, 8);


/* ---- 第 094 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_094(int base_094, int limit_094)
{
    int sum_094 = 0;            // 10 进制整型
    int step_094 = 0x5E;   // 16 进制整型（值随段落变化）
    double ratio_094 = 10.25;    // 双精度常量
    double sci_094 = 8.750000e-03;      // 带指数的双精度常量
    char *tag_094 = "chunk 094 ok";
    int idx_094;
    for (idx_094 = 0; idx_094 < limit_094; idx_094++)
    {
        if (idx_094 % 2 == 0 && base_094 >= 10)   /* 取模与逻辑与 */
        {
            sum_094 = sum_094 + idx_094 * step_094;
        }
        else
        {
            sum_094 -= idx_094;
        }
    }
    while (sum_094 > limit_094)
    {
        sum_094 = sum_094 / 2;
    }
    if (sum_094 <= 0 || ratio_094 != 0.0)
    {
        sum_094 = (sum_094 << 1) ^ 0xFF;          // 扩展操作符
        sum_094 += step_094;
    }
    return sum_094;
}

    total = total + compute_094(45, 9);


/* ---- 第 095 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_095(int base_095, int limit_095)
{
    int sum_095 = 0;            // 10 进制整型
    int step_095 = 0x5F;   // 16 进制整型（值随段落变化）
    double ratio_095 = 10.75;    // 双精度常量
    double sci_095 = 1.000000e-02;      // 带指数的双精度常量
    char *tag_095 = "chunk 095 ok";
    int idx_095;
    for (idx_095 = 0; idx_095 < limit_095; idx_095++)
    {
        if (idx_095 % 2 == 0 && base_095 >= 10)   /* 取模与逻辑与 */
        {
            sum_095 = sum_095 + idx_095 * step_095;
        }
        else
        {
            sum_095 -= idx_095;
        }
    }
    while (sum_095 > limit_095)
    {
        sum_095 = sum_095 / 2;
    }
    if (sum_095 <= 0 || ratio_095 != 0.0)
    {
        sum_095 = (sum_095 << 1) ^ 0xFF;          // 扩展操作符
        sum_095 += step_095;
    }
    return sum_095;
}

    total = total + compute_095(46, 10);


/* ---- 第 096 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_096(int base_096, int limit_096)
{
    int sum_096 = 0;            // 10 进制整型
    int step_096 = 0x60;   // 16 进制整型（值随段落变化）
    double ratio_096 = 11.25;    // 双精度常量
    double sci_096 = 1.250000e-03;      // 带指数的双精度常量
    char *tag_096 = "chunk 096 ok";
    int idx_096;
    for (idx_096 = 0; idx_096 < limit_096; idx_096++)
    {
        if (idx_096 % 2 == 0 && base_096 >= 10)   /* 取模与逻辑与 */
        {
            sum_096 = sum_096 + idx_096 * step_096;
        }
        else
        {
            sum_096 -= idx_096;
        }
    }
    while (sum_096 > limit_096)
    {
        sum_096 = sum_096 / 2;
    }
    if (sum_096 <= 0 || ratio_096 != 0.0)
    {
        sum_096 = (sum_096 << 1) ^ 0xFF;          // 扩展操作符
        sum_096 += step_096;
    }
    return sum_096;
}

    total = total + compute_096(47, 11);


/* ---- 第 097 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_097(int base_097, int limit_097)
{
    int sum_097 = 0;            // 10 进制整型
    int step_097 = 0x61;   // 16 进制整型（值随段落变化）
    double ratio_097 = 11.75;    // 双精度常量
    double sci_097 = 2.500000e-03;      // 带指数的双精度常量
    char *tag_097 = "chunk 097 ok";
    int idx_097;
    for (idx_097 = 0; idx_097 < limit_097; idx_097++)
    {
        if (idx_097 % 2 == 0 && base_097 >= 10)   /* 取模与逻辑与 */
        {
            sum_097 = sum_097 + idx_097 * step_097;
        }
        else
        {
            sum_097 -= idx_097;
        }
    }
    while (sum_097 > limit_097)
    {
        sum_097 = sum_097 / 2;
    }
    if (sum_097 <= 0 || ratio_097 != 0.0)
    {
        sum_097 = (sum_097 << 1) ^ 0xFF;          // 扩展操作符
        sum_097 += step_097;
    }
    return sum_097;
}

    total = total + compute_097(48, 12);


/* ---- 第 098 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_098(int base_098, int limit_098)
{
    int sum_098 = 0;            // 10 进制整型
    int step_098 = 0x62;   // 16 进制整型（值随段落变化）
    double ratio_098 = 12.25;    // 双精度常量
    double sci_098 = 3.750000e-03;      // 带指数的双精度常量
    char *tag_098 = "chunk 098 ok";
    int idx_098;
    for (idx_098 = 0; idx_098 < limit_098; idx_098++)
    {
        if (idx_098 % 2 == 0 && base_098 >= 10)   /* 取模与逻辑与 */
        {
            sum_098 = sum_098 + idx_098 * step_098;
        }
        else
        {
            sum_098 -= idx_098;
        }
    }
    while (sum_098 > limit_098)
    {
        sum_098 = sum_098 / 2;
    }
    if (sum_098 <= 0 || ratio_098 != 0.0)
    {
        sum_098 = (sum_098 << 1) ^ 0xFF;          // 扩展操作符
        sum_098 += step_098;
    }
    return sum_098;
}

    total = total + compute_098(49, 13);


/* ---- 第 099 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_099(int base_099, int limit_099)
{
    int sum_099 = 0;            // 10 进制整型
    int step_099 = 0x63;   // 16 进制整型（值随段落变化）
    double ratio_099 = 12.75;    // 双精度常量
    double sci_099 = 5.000000e-03;      // 带指数的双精度常量
    char *tag_099 = "chunk 099 ok";
    int idx_099;
    for (idx_099 = 0; idx_099 < limit_099; idx_099++)
    {
        if (idx_099 % 2 == 0 && base_099 >= 10)   /* 取模与逻辑与 */
        {
            sum_099 = sum_099 + idx_099 * step_099;
        }
        else
        {
            sum_099 -= idx_099;
        }
    }
    while (sum_099 > limit_099)
    {
        sum_099 = sum_099 / 2;
    }
    if (sum_099 <= 0 || ratio_099 != 0.0)
    {
        sum_099 = (sum_099 << 1) ^ 0xFF;          // 扩展操作符
        sum_099 += step_099;
    }
    return sum_099;
}

    total = total + compute_099(50, 14);


/* ---- 第 100 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_100(int base_100, int limit_100)
{
    int sum_100 = 0;            // 10 进制整型
    int step_100 = 0x64;   // 16 进制整型（值随段落变化）
    double ratio_100 = 13.25;    // 双精度常量
    double sci_100 = 6.250000e-03;      // 带指数的双精度常量
    char *tag_100 = "chunk 100 ok";
    int idx_100;
    for (idx_100 = 0; idx_100 < limit_100; idx_100++)
    {
        if (idx_100 % 2 == 0 && base_100 >= 10)   /* 取模与逻辑与 */
        {
            sum_100 = sum_100 + idx_100 * step_100;
        }
        else
        {
            sum_100 -= idx_100;
        }
    }
    while (sum_100 > limit_100)
    {
        sum_100 = sum_100 / 2;
    }
    if (sum_100 <= 0 || ratio_100 != 0.0)
    {
        sum_100 = (sum_100 << 1) ^ 0xFF;          // 扩展操作符
        sum_100 += step_100;
    }
    return sum_100;
}

    total = total + compute_100(1, 15);

    /* 每 20 段打一条日志 */
    char *log_100 = "checkpoint 100";


/* ---- 第 101 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_101(int base_101, int limit_101)
{
    int sum_101 = 0;            // 10 进制整型
    int step_101 = 0x65;   // 16 进制整型（值随段落变化）
    double ratio_101 = 13.75;    // 双精度常量
    double sci_101 = 7.500000e-03;      // 带指数的双精度常量
    char *tag_101 = "chunk 101 ok";
    int idx_101;
    for (idx_101 = 0; idx_101 < limit_101; idx_101++)
    {
        if (idx_101 % 2 == 0 && base_101 >= 10)   /* 取模与逻辑与 */
        {
            sum_101 = sum_101 + idx_101 * step_101;
        }
        else
        {
            sum_101 -= idx_101;
        }
    }
    while (sum_101 > limit_101)
    {
        sum_101 = sum_101 / 2;
    }
    if (sum_101 <= 0 || ratio_101 != 0.0)
    {
        sum_101 = (sum_101 << 1) ^ 0xFF;          // 扩展操作符
        sum_101 += step_101;
    }
    return sum_101;
}

    total = total + compute_101(2, 16);


/* ---- 第 102 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_102(int base_102, int limit_102)
{
    int sum_102 = 0;            // 10 进制整型
    int step_102 = 0x66;   // 16 进制整型（值随段落变化）
    double ratio_102 = 14.25;    // 双精度常量
    double sci_102 = 8.750000e-03;      // 带指数的双精度常量
    char *tag_102 = "chunk 102 ok";
    int idx_102;
    for (idx_102 = 0; idx_102 < limit_102; idx_102++)
    {
        if (idx_102 % 2 == 0 && base_102 >= 10)   /* 取模与逻辑与 */
        {
            sum_102 = sum_102 + idx_102 * step_102;
        }
        else
        {
            sum_102 -= idx_102;
        }
    }
    while (sum_102 > limit_102)
    {
        sum_102 = sum_102 / 2;
    }
    if (sum_102 <= 0 || ratio_102 != 0.0)
    {
        sum_102 = (sum_102 << 1) ^ 0xFF;          // 扩展操作符
        sum_102 += step_102;
    }
    return sum_102;
}

    total = total + compute_102(3, 17);


/* ---- 第 103 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_103(int base_103, int limit_103)
{
    int sum_103 = 0;            // 10 进制整型
    int step_103 = 0x67;   // 16 进制整型（值随段落变化）
    double ratio_103 = 14.75;    // 双精度常量
    double sci_103 = 1.000000e-02;      // 带指数的双精度常量
    char *tag_103 = "chunk 103 ok";
    int idx_103;
    for (idx_103 = 0; idx_103 < limit_103; idx_103++)
    {
        if (idx_103 % 2 == 0 && base_103 >= 10)   /* 取模与逻辑与 */
        {
            sum_103 = sum_103 + idx_103 * step_103;
        }
        else
        {
            sum_103 -= idx_103;
        }
    }
    while (sum_103 > limit_103)
    {
        sum_103 = sum_103 / 2;
    }
    if (sum_103 <= 0 || ratio_103 != 0.0)
    {
        sum_103 = (sum_103 << 1) ^ 0xFF;          // 扩展操作符
        sum_103 += step_103;
    }
    return sum_103;
}

    total = total + compute_103(4, 18);


/* ---- 第 104 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_104(int base_104, int limit_104)
{
    int sum_104 = 0;            // 10 进制整型
    int step_104 = 0x68;   // 16 进制整型（值随段落变化）
    double ratio_104 = 15.25;    // 双精度常量
    double sci_104 = 1.250000e-03;      // 带指数的双精度常量
    char *tag_104 = "chunk 104 ok";
    int idx_104;
    for (idx_104 = 0; idx_104 < limit_104; idx_104++)
    {
        if (idx_104 % 2 == 0 && base_104 >= 10)   /* 取模与逻辑与 */
        {
            sum_104 = sum_104 + idx_104 * step_104;
        }
        else
        {
            sum_104 -= idx_104;
        }
    }
    while (sum_104 > limit_104)
    {
        sum_104 = sum_104 / 2;
    }
    if (sum_104 <= 0 || ratio_104 != 0.0)
    {
        sum_104 = (sum_104 << 1) ^ 0xFF;          // 扩展操作符
        sum_104 += step_104;
    }
    return sum_104;
}

    total = total + compute_104(5, 19);


/* ---- 第 105 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_105(int base_105, int limit_105)
{
    int sum_105 = 0;            // 10 进制整型
    int step_105 = 0x69;   // 16 进制整型（值随段落变化）
    double ratio_105 = 15.75;    // 双精度常量
    double sci_105 = 2.500000e-03;      // 带指数的双精度常量
    char *tag_105 = "chunk 105 ok";
    int idx_105;
    for (idx_105 = 0; idx_105 < limit_105; idx_105++)
    {
        if (idx_105 % 2 == 0 && base_105 >= 10)   /* 取模与逻辑与 */
        {
            sum_105 = sum_105 + idx_105 * step_105;
        }
        else
        {
            sum_105 -= idx_105;
        }
    }
    while (sum_105 > limit_105)
    {
        sum_105 = sum_105 / 2;
    }
    if (sum_105 <= 0 || ratio_105 != 0.0)
    {
        sum_105 = (sum_105 << 1) ^ 0xFF;          // 扩展操作符
        sum_105 += step_105;
    }
    return sum_105;
}

    total = total + compute_105(6, 20);


/* ---- 第 106 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_106(int base_106, int limit_106)
{
    int sum_106 = 0;            // 10 进制整型
    int step_106 = 0x6A;   // 16 进制整型（值随段落变化）
    double ratio_106 = 16.25;    // 双精度常量
    double sci_106 = 3.750000e-03;      // 带指数的双精度常量
    char *tag_106 = "chunk 106 ok";
    int idx_106;
    for (idx_106 = 0; idx_106 < limit_106; idx_106++)
    {
        if (idx_106 % 2 == 0 && base_106 >= 10)   /* 取模与逻辑与 */
        {
            sum_106 = sum_106 + idx_106 * step_106;
        }
        else
        {
            sum_106 -= idx_106;
        }
    }
    while (sum_106 > limit_106)
    {
        sum_106 = sum_106 / 2;
    }
    if (sum_106 <= 0 || ratio_106 != 0.0)
    {
        sum_106 = (sum_106 << 1) ^ 0xFF;          // 扩展操作符
        sum_106 += step_106;
    }
    return sum_106;
}

    total = total + compute_106(7, 21);


/* ---- 第 107 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_107(int base_107, int limit_107)
{
    int sum_107 = 0;            // 10 进制整型
    int step_107 = 0x6B;   // 16 进制整型（值随段落变化）
    double ratio_107 = 16.75;    // 双精度常量
    double sci_107 = 5.000000e-03;      // 带指数的双精度常量
    char *tag_107 = "chunk 107 ok";
    int idx_107;
    for (idx_107 = 0; idx_107 < limit_107; idx_107++)
    {
        if (idx_107 % 2 == 0 && base_107 >= 10)   /* 取模与逻辑与 */
        {
            sum_107 = sum_107 + idx_107 * step_107;
        }
        else
        {
            sum_107 -= idx_107;
        }
    }
    while (sum_107 > limit_107)
    {
        sum_107 = sum_107 / 2;
    }
    if (sum_107 <= 0 || ratio_107 != 0.0)
    {
        sum_107 = (sum_107 << 1) ^ 0xFF;          // 扩展操作符
        sum_107 += step_107;
    }
    return sum_107;
}

    total = total + compute_107(8, 22);


/* ---- 第 108 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_108(int base_108, int limit_108)
{
    int sum_108 = 0;            // 10 进制整型
    int step_108 = 0x6C;   // 16 进制整型（值随段落变化）
    double ratio_108 = 17.25;    // 双精度常量
    double sci_108 = 6.250000e-03;      // 带指数的双精度常量
    char *tag_108 = "chunk 108 ok";
    int idx_108;
    for (idx_108 = 0; idx_108 < limit_108; idx_108++)
    {
        if (idx_108 % 2 == 0 && base_108 >= 10)   /* 取模与逻辑与 */
        {
            sum_108 = sum_108 + idx_108 * step_108;
        }
        else
        {
            sum_108 -= idx_108;
        }
    }
    while (sum_108 > limit_108)
    {
        sum_108 = sum_108 / 2;
    }
    if (sum_108 <= 0 || ratio_108 != 0.0)
    {
        sum_108 = (sum_108 << 1) ^ 0xFF;          // 扩展操作符
        sum_108 += step_108;
    }
    return sum_108;
}

    total = total + compute_108(9, 23);


/* ---- 第 109 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_109(int base_109, int limit_109)
{
    int sum_109 = 0;            // 10 进制整型
    int step_109 = 0x6D;   // 16 进制整型（值随段落变化）
    double ratio_109 = 17.75;    // 双精度常量
    double sci_109 = 7.500000e-03;      // 带指数的双精度常量
    char *tag_109 = "chunk 109 ok";
    int idx_109;
    for (idx_109 = 0; idx_109 < limit_109; idx_109++)
    {
        if (idx_109 % 2 == 0 && base_109 >= 10)   /* 取模与逻辑与 */
        {
            sum_109 = sum_109 + idx_109 * step_109;
        }
        else
        {
            sum_109 -= idx_109;
        }
    }
    while (sum_109 > limit_109)
    {
        sum_109 = sum_109 / 2;
    }
    if (sum_109 <= 0 || ratio_109 != 0.0)
    {
        sum_109 = (sum_109 << 1) ^ 0xFF;          // 扩展操作符
        sum_109 += step_109;
    }
    return sum_109;
}

    total = total + compute_109(10, 24);


/* ---- 第 110 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_110(int base_110, int limit_110)
{
    int sum_110 = 0;            // 10 进制整型
    int step_110 = 0x6E;   // 16 进制整型（值随段落变化）
    double ratio_110 = 18.25;    // 双精度常量
    double sci_110 = 8.750000e-03;      // 带指数的双精度常量
    char *tag_110 = "chunk 110 ok";
    int idx_110;
    for (idx_110 = 0; idx_110 < limit_110; idx_110++)
    {
        if (idx_110 % 2 == 0 && base_110 >= 10)   /* 取模与逻辑与 */
        {
            sum_110 = sum_110 + idx_110 * step_110;
        }
        else
        {
            sum_110 -= idx_110;
        }
    }
    while (sum_110 > limit_110)
    {
        sum_110 = sum_110 / 2;
    }
    if (sum_110 <= 0 || ratio_110 != 0.0)
    {
        sum_110 = (sum_110 << 1) ^ 0xFF;          // 扩展操作符
        sum_110 += step_110;
    }
    return sum_110;
}

    total = total + compute_110(11, 25);


/* ---- 第 111 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_111(int base_111, int limit_111)
{
    int sum_111 = 0;            // 10 进制整型
    int step_111 = 0x6F;   // 16 进制整型（值随段落变化）
    double ratio_111 = 0.25;    // 双精度常量
    double sci_111 = 1.000000e-02;      // 带指数的双精度常量
    char *tag_111 = "chunk 111 ok";
    int idx_111;
    for (idx_111 = 0; idx_111 < limit_111; idx_111++)
    {
        if (idx_111 % 2 == 0 && base_111 >= 10)   /* 取模与逻辑与 */
        {
            sum_111 = sum_111 + idx_111 * step_111;
        }
        else
        {
            sum_111 -= idx_111;
        }
    }
    while (sum_111 > limit_111)
    {
        sum_111 = sum_111 / 2;
    }
    if (sum_111 <= 0 || ratio_111 != 0.0)
    {
        sum_111 = (sum_111 << 1) ^ 0xFF;          // 扩展操作符
        sum_111 += step_111;
    }
    return sum_111;
}

    total = total + compute_111(12, 26);


/* ---- 第 112 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_112(int base_112, int limit_112)
{
    int sum_112 = 0;            // 10 进制整型
    int step_112 = 0x70;   // 16 进制整型（值随段落变化）
    double ratio_112 = 0.75;    // 双精度常量
    double sci_112 = 1.250000e-03;      // 带指数的双精度常量
    char *tag_112 = "chunk 112 ok";
    int idx_112;
    for (idx_112 = 0; idx_112 < limit_112; idx_112++)
    {
        if (idx_112 % 2 == 0 && base_112 >= 10)   /* 取模与逻辑与 */
        {
            sum_112 = sum_112 + idx_112 * step_112;
        }
        else
        {
            sum_112 -= idx_112;
        }
    }
    while (sum_112 > limit_112)
    {
        sum_112 = sum_112 / 2;
    }
    if (sum_112 <= 0 || ratio_112 != 0.0)
    {
        sum_112 = (sum_112 << 1) ^ 0xFF;          // 扩展操作符
        sum_112 += step_112;
    }
    return sum_112;
}

    total = total + compute_112(13, 27);


/* ---- 第 113 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_113(int base_113, int limit_113)
{
    int sum_113 = 0;            // 10 进制整型
    int step_113 = 0x71;   // 16 进制整型（值随段落变化）
    double ratio_113 = 1.25;    // 双精度常量
    double sci_113 = 2.500000e-03;      // 带指数的双精度常量
    char *tag_113 = "chunk 113 ok";
    int idx_113;
    for (idx_113 = 0; idx_113 < limit_113; idx_113++)
    {
        if (idx_113 % 2 == 0 && base_113 >= 10)   /* 取模与逻辑与 */
        {
            sum_113 = sum_113 + idx_113 * step_113;
        }
        else
        {
            sum_113 -= idx_113;
        }
    }
    while (sum_113 > limit_113)
    {
        sum_113 = sum_113 / 2;
    }
    if (sum_113 <= 0 || ratio_113 != 0.0)
    {
        sum_113 = (sum_113 << 1) ^ 0xFF;          // 扩展操作符
        sum_113 += step_113;
    }
    return sum_113;
}

    total = total + compute_113(14, 28);


/* ---- 第 114 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_114(int base_114, int limit_114)
{
    int sum_114 = 0;            // 10 进制整型
    int step_114 = 0x72;   // 16 进制整型（值随段落变化）
    double ratio_114 = 1.75;    // 双精度常量
    double sci_114 = 3.750000e-03;      // 带指数的双精度常量
    char *tag_114 = "chunk 114 ok";
    int idx_114;
    for (idx_114 = 0; idx_114 < limit_114; idx_114++)
    {
        if (idx_114 % 2 == 0 && base_114 >= 10)   /* 取模与逻辑与 */
        {
            sum_114 = sum_114 + idx_114 * step_114;
        }
        else
        {
            sum_114 -= idx_114;
        }
    }
    while (sum_114 > limit_114)
    {
        sum_114 = sum_114 / 2;
    }
    if (sum_114 <= 0 || ratio_114 != 0.0)
    {
        sum_114 = (sum_114 << 1) ^ 0xFF;          // 扩展操作符
        sum_114 += step_114;
    }
    return sum_114;
}

    total = total + compute_114(15, 29);


/* ---- 第 115 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_115(int base_115, int limit_115)
{
    int sum_115 = 0;            // 10 进制整型
    int step_115 = 0x73;   // 16 进制整型（值随段落变化）
    double ratio_115 = 2.25;    // 双精度常量
    double sci_115 = 5.000000e-03;      // 带指数的双精度常量
    char *tag_115 = "chunk 115 ok";
    int idx_115;
    for (idx_115 = 0; idx_115 < limit_115; idx_115++)
    {
        if (idx_115 % 2 == 0 && base_115 >= 10)   /* 取模与逻辑与 */
        {
            sum_115 = sum_115 + idx_115 * step_115;
        }
        else
        {
            sum_115 -= idx_115;
        }
    }
    while (sum_115 > limit_115)
    {
        sum_115 = sum_115 / 2;
    }
    if (sum_115 <= 0 || ratio_115 != 0.0)
    {
        sum_115 = (sum_115 << 1) ^ 0xFF;          // 扩展操作符
        sum_115 += step_115;
    }
    return sum_115;
}

    total = total + compute_115(16, 30);


/* ---- 第 116 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_116(int base_116, int limit_116)
{
    int sum_116 = 0;            // 10 进制整型
    int step_116 = 0x74;   // 16 进制整型（值随段落变化）
    double ratio_116 = 2.75;    // 双精度常量
    double sci_116 = 6.250000e-03;      // 带指数的双精度常量
    char *tag_116 = "chunk 116 ok";
    int idx_116;
    for (idx_116 = 0; idx_116 < limit_116; idx_116++)
    {
        if (idx_116 % 2 == 0 && base_116 >= 10)   /* 取模与逻辑与 */
        {
            sum_116 = sum_116 + idx_116 * step_116;
        }
        else
        {
            sum_116 -= idx_116;
        }
    }
    while (sum_116 > limit_116)
    {
        sum_116 = sum_116 / 2;
    }
    if (sum_116 <= 0 || ratio_116 != 0.0)
    {
        sum_116 = (sum_116 << 1) ^ 0xFF;          // 扩展操作符
        sum_116 += step_116;
    }
    return sum_116;
}

    total = total + compute_116(17, 31);


/* ---- 第 117 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_117(int base_117, int limit_117)
{
    int sum_117 = 0;            // 10 进制整型
    int step_117 = 0x75;   // 16 进制整型（值随段落变化）
    double ratio_117 = 3.25;    // 双精度常量
    double sci_117 = 7.500000e-03;      // 带指数的双精度常量
    char *tag_117 = "chunk 117 ok";
    int idx_117;
    for (idx_117 = 0; idx_117 < limit_117; idx_117++)
    {
        if (idx_117 % 2 == 0 && base_117 >= 10)   /* 取模与逻辑与 */
        {
            sum_117 = sum_117 + idx_117 * step_117;
        }
        else
        {
            sum_117 -= idx_117;
        }
    }
    while (sum_117 > limit_117)
    {
        sum_117 = sum_117 / 2;
    }
    if (sum_117 <= 0 || ratio_117 != 0.0)
    {
        sum_117 = (sum_117 << 1) ^ 0xFF;          // 扩展操作符
        sum_117 += step_117;
    }
    return sum_117;
}

    total = total + compute_117(18, 32);


/* ---- 第 118 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_118(int base_118, int limit_118)
{
    int sum_118 = 0;            // 10 进制整型
    int step_118 = 0x76;   // 16 进制整型（值随段落变化）
    double ratio_118 = 3.75;    // 双精度常量
    double sci_118 = 8.750000e-03;      // 带指数的双精度常量
    char *tag_118 = "chunk 118 ok";
    int idx_118;
    for (idx_118 = 0; idx_118 < limit_118; idx_118++)
    {
        if (idx_118 % 2 == 0 && base_118 >= 10)   /* 取模与逻辑与 */
        {
            sum_118 = sum_118 + idx_118 * step_118;
        }
        else
        {
            sum_118 -= idx_118;
        }
    }
    while (sum_118 > limit_118)
    {
        sum_118 = sum_118 / 2;
    }
    if (sum_118 <= 0 || ratio_118 != 0.0)
    {
        sum_118 = (sum_118 << 1) ^ 0xFF;          // 扩展操作符
        sum_118 += step_118;
    }
    return sum_118;
}

    total = total + compute_118(19, 33);


/* ---- 第 119 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_119(int base_119, int limit_119)
{
    int sum_119 = 0;            // 10 进制整型
    int step_119 = 0x77;   // 16 进制整型（值随段落变化）
    double ratio_119 = 4.25;    // 双精度常量
    double sci_119 = 1.000000e-02;      // 带指数的双精度常量
    char *tag_119 = "chunk 119 ok";
    int idx_119;
    for (idx_119 = 0; idx_119 < limit_119; idx_119++)
    {
        if (idx_119 % 2 == 0 && base_119 >= 10)   /* 取模与逻辑与 */
        {
            sum_119 = sum_119 + idx_119 * step_119;
        }
        else
        {
            sum_119 -= idx_119;
        }
    }
    while (sum_119 > limit_119)
    {
        sum_119 = sum_119 / 2;
    }
    if (sum_119 <= 0 || ratio_119 != 0.0)
    {
        sum_119 = (sum_119 << 1) ^ 0xFF;          // 扩展操作符
        sum_119 += step_119;
    }
    return sum_119;
}

    total = total + compute_119(20, 34);


/* ---- 第 120 段：覆盖循环/分支/常量/表达式/注释 ---- */
int compute_120(int base_120, int limit_120)
{
    int sum_120 = 0;            // 10 进制整型
    int step_120 = 0x78;   // 16 进制整型（值随段落变化）
    double ratio_120 = 4.75;    // 双精度常量
    double sci_120 = 1.250000e-03;      // 带指数的双精度常量
    char *tag_120 = "chunk 120 ok";
    int idx_120;
    for (idx_120 = 0; idx_120 < limit_120; idx_120++)
    {
        if (idx_120 % 2 == 0 && base_120 >= 10)   /* 取模与逻辑与 */
        {
            sum_120 = sum_120 + idx_120 * step_120;
        }
        else
        {
            sum_120 -= idx_120;
        }
    }
    while (sum_120 > limit_120)
    {
        sum_120 = sum_120 / 2;
    }
    if (sum_120 <= 0 || ratio_120 != 0.0)
    {
        sum_120 = (sum_120 << 1) ^ 0xFF;          // 扩展操作符
        sum_120 += step_120;
    }
    return sum_120;
}

    total = total + compute_120(21, 5);

    /* 每 20 段打一条日志 */
    char *log_120 = "checkpoint 120";

    return 0;
}
