"""Specification, bounded answer, negative control and independent reference."""
# ruff: noqa: E501


def first(flags):
    return next((i for i, v in enumerate(flags, 1) if v), 0)


def moves(x, y, z):
    reachable = {x}
    for n in range(z + 1):
        if y in reachable:
            return n
        reachable = {u + d for u in reachable for d in (3, 6)}
    return 99


def stock(x, y, z):
    for day in range(z + 1):
        x = max(0, x + (day == 2) * y - 3)
    return x


def pipeline(x, y, z):
    return sum(min(4, max(0, z - t - 1)) for t in (x, y))


def rotated(x, y, z):
    s = f"{x:04b}"
    for _ in range(y):
        s = s[1:] + s[0]
    return int(s, 2) ^ z


PROGRAMS = {
    1: [
        (
            "合约按顺序要求x不超过6、y距x不超过3、z等于x+y除以7的余数。返回首条违反的编号，从1起，全部通过返回0。",
            "1 if x>6 else 2 if (y-x)*(y-x)>9 else 3 if z!=(x+y)%7 else 0",
            "1 if x>6 else 2 if y-x>3 else 3 if z!=(x+y)%7 else 0",
            lambda x, y, z: first([x > 6, abs(y - x) > 3, z != (x + y) % 7]),
        ),
        (
            "验证三段长度x,y,z能否形成严格三角形。返回首个不小于另两段之和的边长（按输入顺序），不存在返回99。零长度同样按此规则。",
            "x if 2*x>=x+y+z else y if 2*y>=x+y+z else z if 2*z>=x+y+z else 99",
            "x if x>y+z else y if y>x+z else z if z>x+y else 99",
            lambda x, y, z: next(
                (a for a, b, c in [(x, y, z), (y, x, z), (z, x, y)] if a >= b + c), 99
            ),
        ),
        (
            "x与y是两个四位快照，z中置1的位不参与比较。返回从低到高第一个未豁免差异的位权，完全一致返回0。",
            "((x^y)&(15^z))&(0-((x^y)&(15^z)))",
            "(x^y)&(15^z)",
            lambda x, y, z: next((b for b in (1, 2, 4, 8) if x & b != y & b and not z & b), 0),
        ),
        (
            "从计数x开始每轮加y。返回第一个超过上限z的轮次，初始已超限返回0，永不超限返回99。",
            "0 if x>z else 99 if y==0 else (z-x)//y+1",
            "0 if x>=z else 99 if y==0 else (z-x+y-1)//y",
            lambda x, y, z: next((j for j in range(17) if x + j * y > z), 99),
        ),
        (
            "三笔金额x,y,z依次入账，单笔超过9或累计超过18都拒绝。返回第一次拒绝前已入账的总额；全部通过则返回最终总额。",
            "0 if x>9 else x if y>9 else x+y if z>9 else x+y if x+y+z>18 else x+y+z",
            "0 if x>9 else x if y>9 else x+y if z>9 else x+y+z",
            lambda x, y, z: next(
                (
                    sum((x, y, z)[:j])
                    for j, v in enumerate((x, y, z))
                    if v > 9 or sum((x, y, z)[: j + 1]) > 18
                ),
                x + y + z,
            ),
        ),
    ],
    4: [
        (
            "四位数据x的低三位可从y复制，z置1处受保护。其余保留。",
            "x^((x^y)&7&(15^z))",
            "x^((x^y)&7)",
            lambda x, y, z: sum((y if j < 8 and not z & j else x) & j for j in (1, 2, 4, 8)),
        ),
        (
            "x的高两位为标签，低两位为计数。计数增加y后饱和到z低两位代表的上限，不能向标签进位。",
            "(x&12)+(z%4 if x%4+y>z%4 else x%4+y)",
            "(x&12)+((x+y)%4)",
            lambda x, y, z: 4 * (x // 4) + min((x & 3) + y, z & 3),
        ),
        (
            "x为当前四位状态，y请求置位，z请求清零。同一位收到两种请求时保留原值。",
            "(x|(y&(15^z)))&(15^(z&(15^y)))",
            "(x|y)&(15^z)",
            lambda x, y, z: sum((x if bool(y & j) == bool(z & j) else y) & j for j in (1, 2, 4, 8)),
        ),
        (
            "把x的低两位与高两位互换，但仅在y中标记的位置写回，最后再反转z标记的位。",
            "(x^((x^((x%4)*4+x//4))&y))^z",
            "((x%4)*4+x//4)^z",
            lambda x, y, z: (
                sum(
                    ((x & (1 << ((i + 2) % 4)) != 0) if y & (1 << i) else bool(x & (1 << i))) << i
                    for i in range(4)
                )
                ^ z
            ),
        ),
        (
            "从x、y中各取一份四位差异记录。只对z允许的位置，把差异中最低的那一位在x上修正；无差异则保持。",
            "x^(((x^y)&z)&(0-((x^y)&z)))",
            "x^((x^y)&z)",
            lambda x, y, z: next((x ^ j for j in (1, 2, 4, 8) if z & j and x & j != y & j), x),
        ),
    ],
    5: [
        (
            "原有x，尝试扣y，不足不扣。之后独立入账z。若z小于3则只撤销实际扣款。求余额。",
            "x+z if z<3 else x+z if y>x else x-y+z",
            "x if z<3 else x-y+z",
            lambda x, y, z: x + z - y * int(y <= x and z >= 3),
        ),
        (
            "外层事务先给库存x增加y，内层预留z。若预留导致余额低于2，回滚内层；若外层增加后超过20，则整批拒绝。",
            "x if x+y>20 else x+y if x+y-z<2 else x+y-z",
            "x if x+y-z<2 else x+y-z",
            lambda x, y, z: x + int(x + y <= 20) * (y - z * int(x + y >= z + 2)),
        ),
        (
            "四位寄存器初值x。事务先异或y，然后独立写入把z置1的位置强制置1，其余保持。现在回滚异或事务，不能撤掉后写入的位。返回回滚后的寄存器值。",
            "x|z",
            "((x^y)|z)^y",
            lambda x, y, z: sum(b for b in (1, 2, 4, 8) if x & b or z & b),
        ),
        (
            "库存x先入库y，超出15的部分丢弃。再消耗z，不足则用尽。召回本次实际入库的货，假定先消耗旧货。求剩余。",
            "x-z if x>z else 0",
            "x+y-z if x+y<=15 else 15-z",
            lambda x, y, z: ([0] * x + [1] * min(y, 15 - x))[z:].count(0),
        ),
        (
            "x已有积分，增加y后扣z，扣到0为止。若实际扣除不足z，撤销扣分并收1分手续费（最低0），否则提交。",
            "x+y-z if x+y>=z else x+y-1 if x+y else 0",
            "x+y-z if x+y>=z else x",
            lambda x, y, z: max(0, x + y - (1 if z > x + y else z)),
        ),
    ],
    6: [
        (
            "初值x，每步可加3或6，最多z步。返回达到y的最少步数，不可达返回99。",
            "99 if y<x else 99 if (y-x)%3 else 99 if y-x>6*z else (y-x+3)//6",
            "99 if y<x else (y-x+3)//6",
            moves,
        ),
        (
            "环形16槽从x起每步向前6格，至多z步，首次到达y用几步？起点算0步，不可达返99。",
            "99 if (y-x)%2 else 99 if (3*((y-x)//2))%8>z else (3*((y-x)//2))%8",
            "(y-x)%16//6",
            lambda x, y, z: next((t for t in range(z + 1) if (x + 6 * t) % 16 == y), 99),
        ),
        (
            "两盒分别有x、y张卡片。每步从第一盒移两张至第二盒，最多z步，不得透支。求能达到的最小绝对数量差。",
            "y-x if y>=x else x-y-4*z if x-y>4*z else 1 if (x-y)%2 else (x-y)%4",
            "(x-y)%4",
            lambda x, y, z: min(abs(x - y - 4 * j) for j in range(min(x // 2, z) + 1)),
        ),
        (
            "三桶水各x、y、z升，每次可在两桶之间转移恰好3升，不得为负。是否能使三桶相等？能返1，否则0。",
            "0 if (x+y+z)%3 else 0 if (x-y)%3 else 0 if (x-z)%3 else (x-(x+y+z)//3)%3==0",
            "(x+y+z)%3==0",
            lambda x, y, z: int(
                any(
                    all((v - n) % 3 == 0 for v in (x, y, z)) and 3 * n == x + y + z
                    for n in range(16)
                )
            ),
        ),
        (
            "x与y分别为两类票数。一次兑换销毁1张甲票换3张乙票，或反向3换1。是否能恰好得到z张甲票且乙不足3张？能返1，否则0。",
            "(3*x+y)//3==z",
            "(x+y)//3==z",
            lambda x, y, z: int(3 * x + y in range(3 * z, 3 * z + 3)),
        ),
    ],
    11: [
        (
            "库存x，第2天早补y件，每天晚需求3件，不足流失。求第z天结束库存，含第0天。",
            "(x-3 if x>3 else 0) if z==0 else (x-6 if x>6 else 0) if z==1 else ((x-6 if x>6 else 0)+y-(z-1)*3 if (x-6 if x>6 else 0)+y>(z-1)*3 else 0)",
            "x+y-(z+1)*3 if x+y>(z+1)*3 else 0",
            stock,
        ),
        (
            "两台机器第x天、第y天各启动一个独立批次。启动后隔两天起每天交货1件，每批最多4件。求截至第z天含当天累计交货。",
            "(0 if z<=x+1 else 4 if z>x+5 else z-x-1)+(0 if z<=y+1 else 4 if z>y+5 else z-y-1)",
            "(z-x if z>x else 0)+(z-y if z>y else 0)",
            pipeline,
        ),
        (
            "消息在时刻x发出，时刻y撤回。传输需3个时间单位，撤回只在发出后且严格早于到达时有效。到z为止已送达返回1，否则0。",
            "0 if z<x+3 else 1 if y<x else y>=x+3",
            "z>=x+3",
            lambda x, y, z: int(x + 3 <= z and y not in range(x, x + 3)),
        ),
        (
            "从第0天至第z天每天发出x份申请，每份延迟y天获批，获批当天及次日有效。求第z天有效份数。",
            "0 if z<y else x if z==y else 2*x",
            "x*(z-y+1) if z>=y else 0",
            lambda x, y, z: sum(x for d in range(z + 1) if d + y <= z <= d + y + 1),
        ),
        (
            "时钟周期16，记录生成刻度x、y，当前z。记录年龄均小于16，只有年龄至少2才可用。返回最新可用记录的年龄；若均不可用则返回两者中更年轻的年龄。",
            "((X if X<Y else Y)+2)%16".replace("X", "((z-x-2)%16)").replace("Y", "((z-y-2)%16)"),
            "(z-x)%16 if x>y else (z-y)%16",
            lambda x, y, z: min(
                [(z - x) % 16, (z - y) % 16], key=lambda v: v if v >= 2 else 16 + v
            ),
        ),
    ],
    16: [
        (
            "低两位x%4按序指示y与z做加、乘、异或、取大值。再加x高两位所表示整数的三倍，结果只保留四位。",
            "((y+z if x%4==0 else y*z if x%4==1 else y^z if x%4==2 else y if y>z else z)+(x//4)*3)%16",
            "(y+z+x//4*3)%16",
            lambda x, y, z: ([y + z, y * z, y ^ z, max(y, z)][x & 3] + (x >> 2) * 3) & 15,
        ),
        (
            "x为四位串，循环左移y位后逐位异或z。返回无符号整数。",
            "((x*(1 if y%4==0 else 2 if y%4==1 else 4 if y%4==2 else 8))%16+x//(16 if y%4==0 else 8 if y%4==1 else 4 if y%4==2 else 2))^z",
            "(2*x)%16^z",
            rotated,
        ),
        (
            "把x和y解释为四位补码有符号数。求两者之差，加无符号偏置z，再饱和到0至15。",
            "15 if X>15 else 0 if X<0 else X".replace("X", "((x^8)-(y^8)+z)"),
            "x-y+z",
            lambda x, y, z: min(15, max(0, x - 16 * (x >= 8) - y + 16 * (y >= 8) + z)),
        ),
        (
            "指令x从最低位起执行：若第0位置位则把y加z；若第1位置位则再与z异或；最后仅当第2位置位才取模8。高位忽略。",
            "(((y+(x%2)*z)^(z if x&2 else 0))%(8 if x&4 else 64))",
            "(y^z)+z",
            lambda x, y, z: ((y + z if x & 1 else y) ^ (z if x & 2 else 0)) & (7 if x & 4 else 63),
        ),
        (
            "将x解释为反射格雷码，解出四位二进制数。若其位于含端点区间[y,z]就返回该数，否则返回99。y大于z时区间为空。",
            "99 if G<y else 99 if G>z else G".replace("G", "(x^(x//2)^(x//4)^(x//8))"),
            "x if y<=x else 99",
            lambda x, y, z: next((n for n in range(y, z + 1) if n ^ (n >> 1) == x), 99),
        ),
    ],
}
