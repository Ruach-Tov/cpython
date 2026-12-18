"""A rectangular moving average of a single integer impulse."""


def lowpass(samples, width):
    return [sum(samples[i-width:i]) / width
            for i in range(width, len(samples)+1)]


if __name__ == '__main__':
    signal = [0] * 8192
    signal[4096] = 1024
    output = lowpass(signal, 256)
    assert output == [0.0]*3841 + [4.0]*256 + [0.0]*3840
    print(len(output), 'outputs with', output.count(4.0), 'samples at 4.0')
