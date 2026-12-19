fn main() {
    let path = std::env::args().nth(1).unwrap();
    let source = std::fs::read_to_string(&path).unwrap();
    eval::registers::configure("native");
    eval::specialize::configure("leaf");
    eval::output::configure("pair");
    selector::configure("direct");
    eval::fusion::configure("all");
    eval::plans::configure("all");
    eval::pathmemo::configure("bounded");
    eval::tailguard::configure("stream");
    for style in [OutputStyle::Expanded, OutputStyle::Compressed] {
        let importer = FsImporter::new(Vec::new());
        let options = Options::default()
            .with_style(style)
            .with_url(&path)
            .with_importer(&importer);
        match compile_with_source_map(&source, &options) {
            Ok(result) => {
                println!("{}", result.source_map.to_json());
                println!("{:?}", result.css);
            }
            Err(error) => println!("Err({error:?})"),
        }
    }
    eval::registers::report();
    report();
    eval::output::report();
    selector::report();
}
