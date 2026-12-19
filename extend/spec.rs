// Reuse the allocator, importer, optimization settings and probes from the driver.
fn main() {
    let mode = std::env::args().nth(1).unwrap();
    eval::registers::configure("native");
    eval::specialize::configure("leaf");
    eval::output::configure("pair");
    selector::configure(&mode);
    for path in std::io::stdin().lines() {
        let path = path.unwrap();
        let source = std::fs::read_to_string(&path).unwrap();
        for style in [OutputStyle::Expanded, OutputStyle::Compressed] {
            let importer = FsImporter::new(Vec::new());
            let options = Options::default()
                .with_style(style)
                .with_url(&path)
                .with_importer(&importer);
            println!("{:?}", compile(&source, &options));
        }
    }
    eval::registers::report();
    report();
    eval::output::report();
    selector::report();
}
