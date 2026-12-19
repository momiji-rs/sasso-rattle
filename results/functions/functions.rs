#![allow(unused_mut, unused_assignments, unused_variables, unreachable_code)]
type Native = fn(&mut [f64], fn(f64, f64) -> bool) -> Option<f64>;
pub fn lookup(code: &[u32]) -> Option<Native> {
    match code {
        [2, 272, 279] => Some(f0),
        [6, 16777987, 197641, 33817857, 1303] => Some(f1),
        [8, 10, 33555205, 779, 67175681, 327945, 100665090, 458761, 12, 279] => Some(f2),
        [9, 66057, 10, 50332677, 1035, 84018689, 393737, 117442562, 524297, 12, 535] => Some(f3),
        [13, 131849, 67175685, 1293, 67093, 198403, 459529, 12, 14, 134285572, 2317, 68115, 658197, 199700, 787209, 12, 12, 12, 791] => {
            Some(f4)
        }
        [15, 66569, 132361, 198153, 67569667, 84478467, 168299265, 101387265, 218893844, 3607] => {
            Some(f5)
        }
        [23, 131849, 10, 67110149, 1291, 395017, 10, 134678789, 2315, 117508611, 167971585, 721673, 201788674, 853769, 12, 234884868, 268636421, 286200328, 4621, 318968834, 1311497, 12, 352327170, 1441801, 12, 791] => {
            Some(f6)
        }
        [61, 50332677, 83953157, 100927240, 134220036, 167840516, 185142280, 201788690, 3341, 986633, 14, 1052947, 1117705, 12, 922121, 4880, 1245193, 70672, 1310985, 352327185, 5645, 5911, 12, 402725137, 6413, 15, 12, 6665, 1776649, 1908233, 10, 521805829, 553787911, 572531464, 8971, 2368777, 10, 18490887, 9739, 18491138, 2562569, 673523969, 2696457, 12, 706489091, 623586305, 2890761, 756952579, 3022345, 790245379, 3152393, 822227458, 3277321, 855782404, 889271811, 907687687, 926169096, 14349, 958151169, 3808265, 12, 12, 505166595, 305871875, 3939337, 7191] => {
            Some(f7)
        }
        _ => None,
    }
}
fn f0(r: &mut [f64], eq: fn(f64, f64) -> bool) -> Option<f64> {
    if r.len() != 2 {
        return None;
    }
    let mut fuel = 10_000u32;
    let mut v0 = r[0];
    let mut v1 = r[1];
    v1 = v0.abs();
    return Some(v1);
    None
}
fn f1(r: &mut [f64], eq: fn(f64, f64) -> bool) -> Option<f64> {
    if r.len() != 6 {
        return None;
    }
    let mut fuel = 10_000u32;
    let mut v0 = r[0];
    let mut v1 = r[1];
    let mut v2 = r[2];
    let mut v3 = r[3];
    let mut v4 = r[4];
    let mut v5 = r[5];
    v3 = v0 * v1;
    v4 = v3;
    v5 = v4 + v2;
    return Some(v5);
    None
}
fn f2(r: &mut [f64], eq: fn(f64, f64) -> bool) -> Option<f64> {
    if r.len() != 8 {
        return None;
    }
    let mut fuel = 10_000u32;
    let mut v0 = r[0];
    let mut v1 = r[1];
    let mut v2 = r[2];
    let mut v3 = r[3];
    let mut v4 = r[4];
    let mut v5 = r[5];
    let mut v6 = r[6];
    let mut v7 = r[7];
    loop {
        v3 = f64::from(v0 > v2);
        if v3 == 0.0 {
            break;
        }
        if fuel == 0 {
            return None;
        }
        fuel -= 1;
        v5 = v1 + v4;
        v1 = v5;
        v7 = v0 - v6;
        v0 = v7;
    }
    return Some(v1);
    None
}
fn f3(r: &mut [f64], eq: fn(f64, f64) -> bool) -> Option<f64> {
    if r.len() != 9 {
        return None;
    }
    let mut fuel = 10_000u32;
    let mut v0 = r[0];
    let mut v1 = r[1];
    let mut v2 = r[2];
    let mut v3 = r[3];
    let mut v4 = r[4];
    let mut v5 = r[5];
    let mut v6 = r[6];
    let mut v7 = r[7];
    let mut v8 = r[8];
    v2 = v1;
    loop {
        v4 = f64::from(v0 > v3);
        if v4 == 0.0 {
            break;
        }
        if fuel == 0 {
            return None;
        }
        fuel -= 1;
        v6 = v2 + v5;
        v2 = v6;
        v8 = v0 - v7;
        v0 = v8;
    }
    return Some(v2);
    None
}
fn f4(r: &mut [f64], eq: fn(f64, f64) -> bool) -> Option<f64> {
    if r.len() != 13 {
        return None;
    }
    let mut fuel = 10_000u32;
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
    v3 = v2;
    v5 = f64::from(v1 > v4);
    if v5 != 0.0 {
        if v1.fract() != 0.0 || !(1.0..=10000.0).contains(&v1) {
            return None;
        }
        for i in 1..=v1 as u32 {
            v6 = f64::from(i);
            if fuel == 0 {
                return None;
            }
            fuel -= 1;
            v7 = v3 * v0;
            v3 = v7;
        }
    } else {
        v9 = f64::from(v1 < v8);
        if v9 != 0.0 {
            v10 = -v1;
            if v10.fract() != 0.0 || !(1.0..=10000.0).contains(&v10) {
                return None;
            }
            for i in 1..=v10 as u32 {
                v11 = f64::from(i);
                if fuel == 0 {
                    return None;
                }
                fuel -= 1;
                v12 = v3 / v0;
                v3 = v12;
            }
        }
    }
    return Some(v3);
    None
}
fn f5(r: &mut [f64], eq: fn(f64, f64) -> bool) -> Option<f64> {
    if r.len() != 15 {
        return None;
    }
    let mut fuel = 10_000u32;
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
    v4 = v1;
    v5 = v2;
    v6 = v3;
    v8 = v7 * v4;
    v10 = v9 * v5;
    v11 = v8 + v10;
    v12 = v11 + v6;
    v14 = v12 / v13;
    return Some(v14);
    None
}
fn f6(r: &mut [f64], eq: fn(f64, f64) -> bool) -> Option<f64> {
    if r.len() != 23 {
        return None;
    }
    let mut fuel = 10_000u32;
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
    v3 = v2;
    loop {
        v5 = f64::from(v0 > v4);
        if v5 == 0.0 {
            break;
        }
        if fuel == 0 {
            return None;
        }
        fuel -= 1;
        v7 = v6;
        loop {
            v9 = f64::from(v7 > v8);
            if v9 == 0.0 {
                break;
            }
            if fuel == 0 {
                return None;
            }
            fuel -= 1;
            v10 = v1 * v7;
            v11 = v3 + v10;
            v3 = v11;
            v13 = v7 - v12;
            v7 = v13;
        }
        v15 = f64::from(v0 < v14);
        v17 = f64::from(v3 > v16);
        v18 = f64::from(v15 != 0.0 && v17 != 0.0);
        if v18 != 0.0 {
            v20 = v3 - v19;
            v3 = v20;
        }
        v22 = v0 - v21;
        v0 = v22;
    }
    return Some(v3);
    None
}
fn f7(r: &mut [f64], eq: fn(f64, f64) -> bool) -> Option<f64> {
    if r.len() != 61 {
        return None;
    }
    let mut fuel = 10_000u32;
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
    let mut v33 = r[33];
    let mut v34 = r[34];
    let mut v35 = r[35];
    let mut v36 = r[36];
    let mut v37 = r[37];
    let mut v38 = r[38];
    let mut v39 = r[39];
    let mut v40 = r[40];
    let mut v41 = r[41];
    let mut v42 = r[42];
    let mut v43 = r[43];
    let mut v44 = r[44];
    let mut v45 = r[45];
    let mut v46 = r[46];
    let mut v47 = r[47];
    let mut v48 = r[48];
    let mut v49 = r[49];
    let mut v50 = r[50];
    let mut v51 = r[51];
    let mut v52 = r[52];
    let mut v53 = r[53];
    let mut v54 = r[54];
    let mut v55 = r[55];
    let mut v56 = r[56];
    let mut v57 = r[57];
    let mut v58 = r[58];
    let mut v59 = r[59];
    let mut v60 = r[60];
    v4 = f64::from(v0 > v3);
    v6 = f64::from(v1 > v5);
    v7 = f64::from(v4 != 0.0 && v6 != 0.0);
    v9 = f64::from(v0 < v8);
    v11 = f64::from(v1 < v10);
    v12 = f64::from(v9 != 0.0 && v11 != 0.0);
    v13 = f64::from(v7 != 0.0 || v12 != 0.0);
    if v13 != 0.0 {
        v14 = v15;
    } else {
        v17 = -v16;
        v14 = v17;
    }
    v18 = v14;
    v19 = v0.abs();
    v0 = v19;
    v20 = v1.abs();
    v1 = v20;
    v22 = f64::from(eq(v0, v21));
    if v22 != 0.0 {
        return Some(v23);
    }
    v25 = f64::from(eq(v1, v24));
    if v25 != 0.0 {
        return None;
    }
    v26 = v0;
    v28 = v27;
    v30 = v29;
    loop {
        v32 = f64::from(v26 > v31);
        v34 = f64::from(v2 >= v33);
        v35 = f64::from(v32 != 0.0 && v34 != 0.0);
        if v35 == 0.0 {
            break;
        }
        if fuel == 0 {
            return None;
        }
        fuel -= 1;
        v37 = v36;
        loop {
            v38 = f64::from(v26 >= v1);
            if v38 == 0.0 {
                break;
            }
            if fuel == 0 {
                return None;
            }
            fuel -= 1;
            v39 = v26 - v1;
            v26 = v39;
            v41 = v37 + v40;
            v37 = v41;
        }
        v43 = v28 * v42;
        v44 = v43 + v37;
        v28 = v44;
        v46 = v30 * v45;
        v30 = v46;
        v48 = v26 * v47;
        v26 = v48;
        v50 = v2 - v49;
        v2 = v50;
        v52 = f64::from(v2 < v51);
        v54 = v1 * v53;
        v55 = f64::from(v26 >= v54);
        v56 = f64::from(v52 != 0.0 && v55 != 0.0);
        if v56 != 0.0 {
            v58 = v28 + v57;
            v28 = v58;
        }
    }
    v59 = v28 * v30;
    v60 = v59 * v18;
    v28 = v60;
    return Some(v28);
    None
}
