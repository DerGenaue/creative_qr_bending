package com.google.zxing.qrcode.detector; // this package gives access to ZXing's detection steps

import com.google.zxing.BinaryBitmap;
import com.google.zxing.LuminanceSource;
import com.google.zxing.MultiFormatReader;
import com.google.zxing.NotFoundException;
import com.google.zxing.PlanarYUVLuminanceSource;
import com.google.zxing.ReaderException;
import com.google.zxing.Result;
import com.google.zxing.ResultPoint;
import com.google.zxing.common.BitMatrix;
import com.google.zxing.common.DetectorResult;
import com.google.zxing.common.HybridBinarizer;
import java.io.BufferedInputStream;
import java.io.DataInputStream;
import java.io.EOFException;
import java.io.IOException;
import java.io.PrintStream;

/**
 * Reads grey pictures from standard input and answers each with one line.
 *
 * Input: three ints (width, height, flags), then width x height brightness bytes.
 * Flags: 1 read the picture, 2 read it inverted, 4 say how far the detection gets.
 * Answer: three parts separated by the character 1. The first two are "FORMAT text" or "-".
 * The third is empty or "corners", "gridsize TAB estimate" or "grid TAB estimate TAB points TAB
 * marks". The marks are pixel positions "x,y;x,y;...": bottom left, top left and top right corner
 * marker, then the small marker if it was found.
 */
public final class Bench {
  private static final String SEPARATOR = "\u0001";

  /** All barcode formats, local thresholds, no extra effort. */
  private static String read(LuminanceSource picture) {
    try {
      Result result = new MultiFormatReader().decode(new BinaryBitmap(new HybridBinarizer(picture)));
      return result.getBarcodeFormat() + " " + result.getText().replaceAll("\\s", " ");
    } catch (ReaderException e) {
      return "-";
    }
  }

  /** Opens up the protected steps of ZXing's detector. */
  private static final class Steps extends Detector {
    Steps(BitMatrix picture) {
      super(picture);
    }

    /** Points across, estimated from the marker distance and the marker width. */
    double estimate(FinderPatternInfo corners) {
      ResultPoint topLeft = corners.getTopLeft();
      ResultPoint topRight = corners.getTopRight();
      ResultPoint bottomLeft = corners.getBottomLeft();
      float point = calculateModuleSize(topLeft, topRight, bottomLeft);
      float distances =
          ResultPoint.distance(topLeft, topRight) + ResultPoint.distance(topLeft, bottomLeft);
      return distances / 2 / point + 7;
    }

    DetectorResult grid(FinderPatternInfo corners) throws ReaderException {
      return processFinderPatternInfo(corners);
    }
  }

  private static String detect(LuminanceSource picture) {
    Steps steps;
    FinderPatternInfo corners;
    try {
      BitMatrix black = new HybridBinarizer(picture).getBlackMatrix();
      steps = new Steps(black);
      corners = new FinderPatternFinder(black, null).find(null);
    } catch (NotFoundException e) {
      return "corners";
    }
    double estimate = steps.estimate(corners);
    try {
      DetectorResult found = steps.grid(corners);
      BitMatrix grid = found.getBits();
      StringBuilder points = new StringBuilder();
      for (int y = 0; y < grid.getHeight(); y++) {
        for (int x = 0; x < grid.getWidth(); x++) {
          points.append(grid.get(x, y) ? '1' : '0');
        }
      }
      StringBuilder marks = new StringBuilder();
      for (ResultPoint mark : found.getPoints()) {
        marks.append(marks.length() > 0 ? ";" : "").append(mark.getX()).append(',').append(mark.getY());
      }
      return "grid\t" + estimate + "\t" + points + "\t" + marks;
    } catch (ReaderException e) {
      return "gridsize\t" + estimate;
    }
  }

  public static void main(String[] args) throws IOException {
    DataInputStream in = new DataInputStream(new BufferedInputStream(System.in, 1 << 20));
    PrintStream out = new PrintStream(System.out, true, "UTF-8");
    while (true) {
      int width;
      try {
        width = in.readInt();
      } catch (EOFException e) {
        return;
      }
      int height = in.readInt();
      int flags = in.readInt();
      byte[] brightness = new byte[width * height];
      in.readFully(brightness);
      LuminanceSource picture =
          new PlanarYUVLuminanceSource(brightness, width, height, 0, 0, width, height, false);
      out.println(
          ((flags & 1) != 0 ? read(picture) : "-") + SEPARATOR
              + ((flags & 2) != 0 ? read(picture.invert()) : "-") + SEPARATOR
              + ((flags & 4) != 0 ? detect(picture) : ""));
    }
  }
}
