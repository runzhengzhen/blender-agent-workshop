import Foundation
import Vision
import ImageIO

let input = CommandLine.arguments[1]
let output = CommandLine.arguments[2]
let url = URL(fileURLWithPath: input)
let source = CGImageSourceCreateWithURL(url as CFURL, nil)!
let image = CGImageSourceCreateImageAtIndex(source, 0, nil)!
let request = VNDetectFaceLandmarksRequest()
request.usesCPUOnly = true
try VNImageRequestHandler(cgImage: image, options: [:]).perform([request])
guard let face = request.results?.max(by: {$0.boundingBox.width < $1.boundingBox.width}),
      let landmarks = face.landmarks else { fatalError("No face landmarks found") }
let box = face.boundingBox
func points(_ region: VNFaceLandmarkRegion2D?) -> [[Double]] {
    guard let region = region else { return [] }
    return (0..<region.pointCount).map { i in
        let p = region.normalizedPoints[i]
        return [Double((box.minX + CGFloat(p.x)*box.width)*CGFloat(image.width)),
                Double((1-box.minY-CGFloat(p.y)*box.height)*CGFloat(image.height))]
    }
}
let report: [String: Any] = [
    "source": input,
    "image_size": [image.width,image.height],
    "face_box": [box.minX,box.minY,box.width,box.height],
    "face_contour": points(landmarks.faceContour),
    "left_eyebrow": points(landmarks.leftEyebrow),
    "right_eyebrow": points(landmarks.rightEyebrow),
    "nose": points(landmarks.nose),
    "nose_crest": points(landmarks.noseCrest),
    "median_line": points(landmarks.medianLine),
    "outer_lips": points(landmarks.outerLips),
    "inner_lips": points(landmarks.innerLips)
]
let data = try JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted,.sortedKeys])
try data.write(to: URL(fileURLWithPath:output))
print(String(data:data,encoding:.utf8)!)
