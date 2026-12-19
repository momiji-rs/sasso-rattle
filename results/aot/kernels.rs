#![allow(unused_mut, unused_assignments, unused_variables)]
type Kernel = fn(&mut [f64]) -> Option<usize>;
#[inline(never)]
pub fn lookup(code: &[u32]) -> Option<Kernel> {
    match code {
        [8, 16777733, 459274, 67306753, 328457, 100665090, 458761, 11] => Some(k0),
        [22, 16777733, 1311242, 197641, 84149765, 722442, 67635459, 151456257, 657161, 184814594, 787465, 196619, 218107396, 252121093, 269357320, 1118474, 302453506, 1246985, 335549698, 1376265, 11] => {
            Some(k1)
        }
        [33, 16777733, 67306759, 84018696, 1902090, 460809, 150997511, 789002, 150997762, 720905, 201854209, 854025, 327691, 252579843, 135270657, 1117705, 319951875, 1315337, 352327171, 1441801, 386078722, 1573641, 419633668, 453581827, 469769479, 488250888, 1842698, 521019393, 2100745, 11] => {
            Some(k2)
        }
        _ => None,
    }
}
fn k0(r: &mut [f64]) -> Option<usize> {
    if r.len() != 8 {
        return None;
    }
    let mut steps = 0usize;
    let mut v0 = r[0];
    let mut v1 = r[1];
    let mut v2 = r[2];
    let mut v3 = r[3];
    let mut v4 = r[4];
    let mut v5 = r[5];
    let mut v6 = r[6];
    let mut v7 = r[7];
    loop {
        steps += 1;
        v2 = f64::from(v0 > v1);
        steps += 1;
        if v2 == 0.0 {
            break;
        }
        steps += 1;
        v5 = v3 + v4;
        steps += 1;
        v3 = v5;
        steps += 1;
        v7 = v0 - v6;
        steps += 1;
        v0 = v7;
        steps += 1;
        if steps >= 100_000 {
            return None;
        }
    }
    if steps >= 100_000 {
        return None;
    }
    r[0] = v0;
    r[3] = v3;
    Some(steps)
}
fn k1(r: &mut [f64]) -> Option<usize> {
    if r.len() != 22 {
        return None;
    }
    let mut steps = 0usize;
    let mut v0 = r[0];
    let mut v1 = r[1];
    let mut v2 = r[2];
    let mut v3 = r[3];
    let mut v4 = r[4];
    let mut v5 = r[5];
    let mut v6 = r[6];
    let mut v7 = r[7];
    let mut v8 = r[8];
    let mut v9 = r[9];
    let mut v10 = r[10];
    let mut v11 = r[11];
    let mut v12 = r[12];
    let mut v13 = r[13];
    let mut v14 = r[14];
    let mut v15 = r[15];
    let mut v16 = r[16];
    let mut v17 = r[17];
    let mut v18 = r[18];
    let mut v19 = r[19];
    let mut v20 = r[20];
    let mut v21 = r[21];
    loop {
        steps += 1;
        v2 = f64::from(v0 > v1);
        steps += 1;
        if v2 == 0.0 {
            break;
        }
        steps += 1;
        v4 = v3;
        loop {
            steps += 1;
            v6 = f64::from(v4 > v5);
            steps += 1;
            if v6 == 0.0 {
                break;
            }
            steps += 1;
            v9 = v8 * v4;
            steps += 1;
            v10 = v7 + v9;
            steps += 1;
            v7 = v10;
            steps += 1;
            v12 = v4 - v11;
            steps += 1;
            v4 = v12;
            steps += 1;
            if steps >= 100_000 {
                return None;
            }
        }
        steps += 1;
        v14 = f64::from(v0 < v13);
        steps += 1;
        v16 = f64::from(v7 > v15);
        steps += 1;
        v17 = f64::from(v14 != 0.0 && v16 != 0.0);
        steps += 1;
        if v17 != 0.0 {
            steps += 1;
            v19 = v7 - v18;
            steps += 1;
            v7 = v19;
        }
        steps += 1;
        v21 = v0 - v20;
        steps += 1;
        v0 = v21;
        steps += 1;
        if steps >= 100_000 {
            return None;
        }
    }
    if steps >= 100_000 {
        return None;
    }
    r[0] = v0;
    r[4] = v4;
    r[7] = v7;
    Some(steps)
}
fn k2(r: &mut [f64]) -> Option<usize> {
    if r.len() != 33 {
        return None;
    }
    let mut steps = 0usize;
    let mut v0 = r[0];
    let mut v1 = r[1];
    let mut v2 = r[2];
    let mut v3 = r[3];
    let mut v4 = r[4];
    let mut v5 = r[5];
    let mut v6 = r[6];
    let mut v7 = r[7];
    let mut v8 = r[8];
    let mut v9 = r[9];
    let mut v10 = r[10];
    let mut v11 = r[11];
    let mut v12 = r[12];
    let mut v13 = r[13];
    let mut v14 = r[14];
    let mut v15 = r[15];
    let mut v16 = r[16];
    let mut v17 = r[17];
    let mut v18 = r[18];
    let mut v19 = r[19];
    let mut v20 = r[20];
    let mut v21 = r[21];
    let mut v22 = r[22];
    let mut v23 = r[23];
    let mut v24 = r[24];
    let mut v25 = r[25];
    let mut v26 = r[26];
    let mut v27 = r[27];
    let mut v28 = r[28];
    let mut v29 = r[29];
    let mut v30 = r[30];
    let mut v31 = r[31];
    let mut v32 = r[32];
    loop {
        steps += 1;
        v2 = f64::from(v0 > v1);
        steps += 1;
        v5 = f64::from(v3 >= v4);
        steps += 1;
        v6 = f64::from(v2 != 0.0 && v5 != 0.0);
        steps += 1;
        if v6 == 0.0 {
            break;
        }
        steps += 1;
        v8 = v7;
        loop {
            steps += 1;
            v10 = f64::from(v0 >= v9);
            steps += 1;
            if v10 == 0.0 {
                break;
            }
            steps += 1;
            v11 = v0 - v9;
            steps += 1;
            v0 = v11;
            steps += 1;
            v13 = v8 + v12;
            steps += 1;
            v8 = v13;
            steps += 1;
            if steps >= 100_000 {
                return None;
            }
        }
        steps += 1;
        v16 = v14 * v15;
        steps += 1;
        v17 = v16 + v8;
        steps += 1;
        v14 = v17;
        steps += 1;
        v20 = v18 * v19;
        steps += 1;
        v18 = v20;
        steps += 1;
        v22 = v0 * v21;
        steps += 1;
        v0 = v22;
        steps += 1;
        v24 = v3 - v23;
        steps += 1;
        v3 = v24;
        steps += 1;
        v26 = f64::from(v3 < v25);
        steps += 1;
        v28 = v9 * v27;
        steps += 1;
        v29 = f64::from(v0 >= v28);
        steps += 1;
        v30 = f64::from(v26 != 0.0 && v29 != 0.0);
        steps += 1;
        if v30 != 0.0 {
            steps += 1;
            v32 = v14 + v31;
            steps += 1;
            v14 = v32;
        }
        steps += 1;
        if steps >= 100_000 {
            return None;
        }
    }
    if steps >= 100_000 {
        return None;
    }
    r[0] = v0;
    r[3] = v3;
    r[8] = v8;
    r[14] = v14;
    r[18] = v18;
    Some(steps)
}
