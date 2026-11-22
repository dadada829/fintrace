/* sample_ok.c —— 正常样例：覆盖全部单词种类，应"无词法错误" */
// 本文件用于验证词法分析器的正向识别能力（单行注释演示）

int main()
{
    /* 多行注释演示：下面是各类常量与标识符 */
    int x = 23;                 // 10 进制整型
    int hex_val = 0x1F;         // 16 进制整型（大写 X 也支持）
    int mask = 0Xff;
    float pi = 3.14;            // 双精度常量：常规写法
    float half = 0.5;
    float trail = 12.;          // 尾数为 12. 是合法的双精度数
    float sci_hi = 12.2E+2;     // 带指数的双精度数
    float sci_lo = 12.e-3;      // 12.E+2 形式（尾数无小数部分）同样合法
    float lead0 = 0.5E+02;      // 尾数与指数前导 0 允许
    char *s1 = "hello, world";
    char *s2 = "string with escapes: \"q\" and \\ and \n end";
    x = x + 1;                  // 扩展操作符：复合赋值
    x += 2;
    x *= 3;
    x = x - 1;
    if (x >= 10 && x <= 100)    // 扩展：&&  /  >= <=
    {
        x = x / 2;
    }
    else
    {
        x = x << 1;             // 扩展：左移
    }
    for (int i = 0; i < 10; i++)
    {
        x = x + i;
    }
    while (x > 0)
    {
        x = x - 1;
    }
    /* 下划线标识符与关键字前缀消歧演示 */
    int _tmp = 1;
    int if_ok = 2;
    return 0;
}
